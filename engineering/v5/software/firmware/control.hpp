#pragma once
#include <cstdint>
#include <cstddef>
#include <cstdio>
#include <cstring>

namespace e1 {

constexpr uint32_t timeout_ms = 200;
constexpr uint32_t max_active_ms = 60000;
constexpr uint32_t startup_ms = 15;
constexpr uint16_t centre_us = 1500;
constexpr unsigned channels = 4;
constexpr std::size_t frame_capacity = 64;

// CRC-16/CCITT-FALSE (IBM-3740): poly 0x1021, init 0xFFFF, no reflections or final XOR.
inline uint16_t crc16(const char* bytes, std::size_t count) {
    uint16_t c = 0xffff;
    for (std::size_t i = 0; i < count; ++i) {
        c ^= uint16_t(static_cast<uint8_t>(bytes[i])) << 8;
        for (int j = 0; j < 8; ++j)
            c = uint16_t((c << 1) ^ ((c & 0x8000) ? 0x1021 : 0));
    }
    return c;
}

struct Inputs {
    bool usb = false;
    bool local = false;
    bool interlock_ok = false;
    bool current_ok = false;
    bool power_good = false;  // High only after the switched rail is actually in range.
    bool ready() const { return usb && local && interlock_ok && current_ok; }
};

struct Reply {
    char text[frame_capacity] = {};
    std::size_t length = 0;
    void set(char kind, uint16_t seq, const char* code) {
        const int n = std::snprintf(text, sizeof text, "%c,%u,%s", kind, unsigned(seq), code);
        const unsigned sum = crc16(text, std::size_t(n));
        std::snprintf(text + n, sizeof(text)-std::size_t(n), "*%04X\n", sum);
        length = std::size_t(n) + 6;
    }
};

class Control {
    char line_[frame_capacity] = {};
    std::size_t used_ = 0;
    bool discard_ = false;
    bool active_ = false;
    bool powered_ = false;
    bool synced_ = false;
    uint16_t expected_ = 0;
    uint32_t started_ = 0, last_ = 0;
    uint16_t pulses_[channels] = {centre_us, centre_us, centre_us, centre_us};
    const char* reason_ = "SYNC";

    void stop(const char* why) {
        powered_ = active_ = synced_ = false;
        reason_ = why;
        for (auto& p : pulses_) p = centre_us;
    }
    void error(Reply& out, const char* code, uint16_t seq=0) {
        stop("SYNC");
        out.set('E', seq, code);
    }
    static bool decimal(const char*& cur, uint16_t& out) {
        uint32_t v = 0;
        unsigned digits = 0;
        while (*cur >= '0' && *cur <= '9') {
            v = 10*v + unsigned(*cur++ - '0');
            if (++digits > 5 || v > 65535) return false;
        }
        if (!digits || (*cur != ',' && *cur != 0)) return false;
        out = uint16_t(v);
        return true;
    }
    void parse(std::size_t n, uint32_t now, Inputs in, Reply& out) {
        if (n < 8 || line_[n-5] != '*') return error(out, "FORMAT");
        uint16_t received = 0;
        for (std::size_t i = n-4; i < n; ++i) {
            char c = line_[i];
            if (c >= '0' && c <= '9') received = uint16_t(received*16 + c-'0');
            else if (c >= 'A' && c <= 'F') received = uint16_t(received*16 + c-'A'+10);
            else return error(out, "FORMAT");
        }
        if (received != crc16(line_, n-5)) return error(out, "CRC");
        line_[n-5] = 0;
        const char op = line_[0];
        const char* cur = line_ + 2;
        uint16_t seq = 0;
        if (line_[1] != ',' || !decimal(cur, seq)) return error(out, "FORMAT");
        if (op == 'D') {
            stop("SYNC");  // A valid D is unconditional, even with an arbitrary sequence number.
            if (*cur) return error(out, "FORMAT", seq);
            synced_ = true;
            expected_ = uint16_t(seq+1);
            return out.set('K', seq, "DISARMED");
        }
        if (op != 'A' && op != 'P') return error(out, "COMMAND", seq);
        uint16_t request[channels] = {};
        for (auto& p : request) {
            if (*cur != ',') return error(out, "FORMAT", seq);
            ++cur;
            if (!decimal(cur, p)) return error(out, "FORMAT", seq);
        }
        if (*cur) return error(out, "FORMAT", seq);
        if (!in.ready()) return error(out, "INTERLOCK", seq);
        if (!synced_) return error(out, reason_, seq);
        if (seq != expected_) return error(out, "SEQ", seq);
        if ((op == 'A') == active_) return error(out, "STATE", seq);
        if ((op == 'A' && in.power_good) || (op == 'P' && !powered_))
            return error(out, "POWER", seq);
        for (unsigned i = 0; i < channels; ++i) {
            int us = request[i];
            if (us < 1100 || us > 1900) return error(out, "RANGE", seq);
            if (op == 'A') {
                if (us < 1450 || us > 1550) return error(out, "NEUTRAL", seq);
            } else if (us - pulses_[i] > 20 || pulses_[i] - us > 20) {
                return error(out, "STEP", seq);
            }
        }
        // Commit all four channels only after all checks pass.
        for (unsigned i = 0; i < channels; ++i) pulses_[i] = request[i];
        if (!active_) started_ = now;
        active_ = true;
        last_ = now;
        expected_ = uint16_t(seq+1);
        out.set('K', seq, "ARMED");
    }

public:
    bool armed() const { return active_; }
    bool driving() const { return active_ && powered_; }
    uint16_t pulse(unsigned i) const { return pulses_[i]; }
    void reset() {
        stop("SYNC");
        used_ = 0;
        discard_ = false;
    }
    void tick(uint32_t now, Inputs in) {
        if (!in.usb) return reset();
        if (!active_) return;
        if (!in.ready()) stop("INTERLOCK");
        else if (uint32_t(now-started_) >= max_active_ms) stop("LIMIT");
        else if (uint32_t(now-last_) >= timeout_ms) stop("TIMEOUT");
        else if ((!powered_ && uint32_t(now-started_) >= startup_ms)
                 || (powered_ && !in.power_good)) stop("POWER");
        else if (in.power_good) powered_ = true;
    }
    // Poll tick() independently of USB bytes. A partial frame never extends the deadline.
    bool receive(char byte, uint32_t now, Inputs in, Reply& out) {
        out.length = 0;
        tick(now,in);
        if (!in.usb) return false;
        if (discard_) {
            if (byte == '\n') discard_ = false;
            return false;
        }
        if (byte == '\n') {
            auto n = used_;
            used_ = 0;
            parse(n, now, in, out);
            return true;
        }
        // A stop prefix is effective before the sender has finished the line. Only a
        // complete, valid stop can establish a fresh sequence.
        if (!used_ && byte == 'D') stop("SYNC");
        if (used_ >= sizeof(line_) - 1 || byte < '!' || byte > '~') {
            error(out, used_ >= sizeof(line_)-1 ? "LONG" : "FORMAT");
            discard_ = true;
            used_ = 0;
            return true;
        }
        line_[used_++] = byte;
        return false;
    }
};

} // namespace e1
