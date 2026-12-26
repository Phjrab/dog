// RP2040 Pico only. An external, normally-off hardware gate is mandatory.
#include "control.hpp"
#include "slew.hpp"
#include <initializer_list>
#include "pico/stdlib.h"
#include "pico/stdio_usb.h"
#include "hardware/clocks.h"
#include "hardware/pwm.h"
#include "hardware/sync.h"
#include "hardware/watchdog.h"
#include "tusb.h"

namespace {
constexpr uint servo_first = 2;       // GP2/3 = slice 1 A/B, GP4/5 = slice 2 A/B
constexpr uint local = 10, interlock = 11, current_ok = 12;
constexpr uint rail_request = 13, buffer_request = 14, heartbeat = 15, power_good = 16;
constexpr uint32_t requests = (1u << rail_request) | (1u << buffer_request);
constexpr uint32_t slices = (1u << 1) | (1u << 2);
static_assert(PICO_VBUS_PIN == 24, "Requires the original Raspberry Pi Pico VBUS sense");
e1::Control state;
e1::Slew slew;
volatile bool trip = false;
bool running = false;

void cut_outputs() {
    gpio_clr_mask(requests);
    if (running) {
        pwm_set_mask_enabled(0);
        pwm_set_both_levels(1, 0, 0);
        pwm_set_both_levels(2, 0, 0);
        running = false;
    }
    slew.clear();
}

void disconnected() {
    cut_outputs();
    state.reset();
    tud_cdc_read_flush();
    tud_cdc_write_clear();
}

void input_fell(uint pin, uint32_t events) {
    if (!(events & GPIO_IRQ_EDGE_FALL)) return;
    // A commanded power-down also drops PG and must not erase the new D sequence.
    if (pin == power_good && !gpio_get_out_level(rail_request)) return;
    gpio_clr_mask(requests);
    trip = true;
}

bool link_ready() {
    if (!gpio_get(PICO_VBUS_PIN) || !tud_cdc_connected()) return false;
    cdc_line_coding_t line{};
    tud_cdc_get_line_coding(&line);
    return line.bit_rate == 115200 && line.stop_bits == 0 && line.parity == 0 && line.data_bits == 8;
}

e1::Inputs sample() {
    return {link_ready(), gpio_get(local), gpio_get(interlock), gpio_get(current_ok),
            gpio_get(power_good)};
}

void apply(uint64_t now) {
    state.tick(uint32_t(now/1000), sample());
    // Edge interrupts can withdraw both permits at any time. Recheck under a short mask.
    const uint32_t irq = save_and_disable_interrupts();
    if (trip || (state.armed() && (!gpio_get(local) || !gpio_get(interlock) ||
            !gpio_get(current_ok) || !gpio_get(PICO_VBUS_PIN) ||
            (state.driving() && !gpio_get(power_good))))) {
        state.reset();
        trip = false;
    }
    if (!state.armed()) {
        cut_outputs();
    } else {
        gpio_put(rail_request, true);
        if (slew.next(now, state)) {
            if (!running) {
                pwm_set_counter(1, 0);
                pwm_set_counter(2, 0);
            }
            pwm_set_both_levels(1, slew.pulse(0), slew.pulse(1));
            pwm_set_both_levels(2, slew.pulse(2), slew.pulse(3));
            if (!running) {
                pwm_set_mask_enabled(slices);
                gpio_put(buffer_request, true);
                running = true;
            }
        }
    }
    restore_interrupts(irq);
}

void configure() {
    for (uint pin : {rail_request,buffer_request,heartbeat}) {
        gpio_init(pin);
        gpio_put(pin, false);
        gpio_set_dir(pin, GPIO_OUT);
    }
    for (uint pin : {local,interlock,current_ok,power_good,uint(PICO_VBUS_PIN)}) {
        gpio_init(pin);
        gpio_set_dir(pin, GPIO_IN);
        if (pin == PICO_VBUS_PIN) gpio_disable_pulls(pin);
        else gpio_pull_down(pin);
        gpio_set_irq_enabled_with_callback(pin, GPIO_IRQ_EDGE_FALL, true, input_fell);
    }
    pwm_config cfg = pwm_get_default_config();
    pwm_config_set_clkdiv(&cfg, float(clock_get_hz(clk_sys)) / 1000000.0f);
    pwm_config_set_wrap(&cfg, 19999);  // 1 tick/us, 20,000 ticks/period
    for (uint slice : {1u,2u}) {
        pwm_init(slice, &cfg, false);
        pwm_set_both_levels(slice, 0, 0);
    }
    for (uint i=0; i<e1::channels; ++i)
        gpio_set_function(servo_first+i, GPIO_FUNC_PWM);
}
} // namespace

// These callbacks run in foreground tud_task() because the SDK USB worker IRQ is disabled.
extern "C" void tud_cdc_line_state_cb(uint8_t, bool dtr, bool) {
    if (!dtr) disconnected();
}
extern "C" void tud_umount_cb() { cut_outputs(); state.reset(); }
extern "C" void tud_suspend_cb(bool) { cut_outputs(); state.reset(); }

int main() {
    configure();
    watchdog_enable(100, false);
    if (!stdio_usb_init()) {
        while (true) tight_loop_contents();  // Leave outputs off. Watchdog retries.
    }
    uint64_t beat = time_us_64();
    bool was_connected = false;
    while (true) {
        tud_task();
        apply(time_us_64());
        bool connected = link_ready();
        if (!connected) {
            if (was_connected) disconnected();
            if (tud_mounted() && tud_cdc_available()) tud_cdc_read_flush();
        } else {
            // Bound the work between USB housekeeping and watchdog checks.
            for (unsigned i=0; i<64 && tud_cdc_available(); ++i) {
                const int value = tud_cdc_read_char();
                if (value < 0) break;
                e1::Reply reply;
                bool ready = state.receive(char(value), uint32_t(time_us_64()/1000), sample(), reply);
                apply(time_us_64());
                if (!ready) continue;
                if (trip || !link_ready() || tud_cdc_write_available() < reply.length ||
                    tud_cdc_write(reply.text, reply.length) != reply.length) {
                    disconnected();  // No blocking writes, no blind continuation after backpressure.
                    break;
                }
                tud_cdc_write_flush();
            }
        }
        was_connected = connected;
        const uint64_t now = time_us_64();
        if (now - beat >= 10000) {
            gpio_xor_mask(1u << heartbeat);
            beat = now;
        }
        watchdog_update();
        tight_loop_contents();
    }
}
