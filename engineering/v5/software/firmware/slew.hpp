#pragma once
#include "control.hpp"

namespace e1 {
// A burst of valid frames must not skip intermediate physical pulse widths.
class Slew {
    uint16_t applied_[channels] = {};
    uint64_t last_ = 0;
    bool running_ = false;
public:
    void clear() { running_ = false; }
    uint16_t pulse(unsigned i) const { return applied_[i]; }
    bool next(uint64_t now_us, const Control& state) {
        if (!state.driving()) {
            clear();
            return false;
        }
        if (running_ && now_us - last_ < 20000) return false;
        for (unsigned i=0; i<channels; ++i) {
            int change = int(state.pulse(i)) - applied_[i];
            if (!running_) applied_[i] = state.pulse(i);
            else applied_[i] = uint16_t(applied_[i] + (change > 20 ? 20 : change < -20 ? -20 : change));
        }
        last_ = now_us;
        running_ = true;
        return true;
    }
};
} // namespace e1
