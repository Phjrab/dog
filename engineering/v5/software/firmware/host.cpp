// Local POSIX stdin/stdout simulator. No GPIO access or serial device discovery.
#include "control.hpp"
#include <cerrno>
#include <chrono>
#include <poll.h>
#include <unistd.h>

static uint32_t now_ms() {
    using namespace std::chrono;
    return uint32_t(duration_cast<milliseconds>(steady_clock::now().time_since_epoch()).count());
}

int main(int argc, char** argv) {
    e1::Inputs inputs;
    inputs.usb = true;
    for (int i=1; i<argc; ++i) {
        if (!std::strcmp(argv[i], "--enable")) inputs.local = true;
        else if (!std::strcmp(argv[i], "--interlock-ok")) inputs.interlock_ok = inputs.current_ok = true;
        else {
            std::fprintf(stderr, "usage: %s [--enable] [--interlock-ok]\n", argv[0]);
            return 2;
        }
    }
    e1::Control state;
    pollfd input{STDIN_FILENO, POLLIN, 0};
    for (;;) {
        inputs.power_good = state.armed();
        state.tick(now_ms(), inputs);
        int n = poll(&input, 1, 1);
        if (n == 0 || (n < 0 && errno == EINTR)) continue;
        if (n < 0 || (input.revents & (POLLERR | POLLNVAL))) return 1;
        char bytes[64];
        auto count = read(STDIN_FILENO, bytes, sizeof bytes);
        if (count <= 0) {
            state.reset();
            return count == 0 ? 0 : 1;
        }
        for (ssize_t i=0; i<count; ++i) {
            inputs.power_good = state.armed();
            e1::Reply reply;
            if (!state.receive(bytes[i], now_ms(), inputs, reply)) continue;
            // The virtual rail follows the request without a startup delay.
            inputs.power_good = state.armed();
            state.tick(now_ms(), inputs);
            if (std::fwrite(reply.text, 1, reply.length, stdout) != reply.length || std::fflush(stdout))
                return 1;
        }
    }
}
