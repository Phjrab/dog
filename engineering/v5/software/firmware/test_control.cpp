#include "control.hpp"
#include "slew.hpp"
#include <cstdio>
#include <cstdlib>
#include <string>

#define CHECK(condition) do { if (!(condition)) { \
    std::fprintf(stderr,"Failed %s:%d: %s\n", __FILE__, __LINE__, #condition); \
    std::exit(1); } } while (false)

static std::string frame(const std::string& text) {
    char end[7];
    std::snprintf(end,sizeof end,"*%04X\n",unsigned(e1::crc16(text.data(),text.size())));
    return text + end;
}
static std::string pulse(char op, int id, int us=1500) {
    const std::string u = "," + std::to_string(us);
    return std::string(1,op) + "," + std::to_string(id) + u+u+u+u;
}

struct Fixture {
    e1::Control ctrl;
    e1::Inputs pins{true,true,true,true,false};
    uint32_t now = 0;

    std::string feed(const std::string& bytes) {
        e1::Reply r;
        std::string answer;
        for (char c : bytes)
            if (ctrl.receive(c, now, pins, r)) answer.append(r.text,r.length);
        return answer;
    }
    void expect(const std::string& cmd, const std::string& reply) {
        auto actual = feed(frame(cmd));
        if (actual != frame(reply)) std::fprintf(stderr,"sent %s, got %s",cmd.c_str(),actual.c_str());
        CHECK(actual == frame(reply));
    }
    void advance(uint32_t ms) {
        now += ms;
        ctrl.tick(now,pins);
    }
    void arm() {
        pins.power_good = false;
        expect("D,0","K,0,DISARMED");
        expect(pulse('A',1),"K,1,ARMED");
        CHECK(ctrl.armed() && !ctrl.driving());
        pins.power_good = true;
        advance(0);
        CHECK(ctrl.driving());
    }
};

static void wire() {
    CHECK(e1::crc16("123456789",9)==0x29B1);
    Fixture f;
    CHECK(!f.ctrl.armed());
    CHECK(f.feed("D,65535*9AAD\n")=="K,65535,DISARMED*8FA9\n");
    CHECK(f.feed("A,0,1500,1500,")=="");
    CHECK(!f.ctrl.armed());
    CHECK(f.feed("1500,1500*A043\n")=="K,0,ARMED*C846\n");
    f.pins.power_good = true;
    CHECK(f.feed("P,1,1500,1500,1500,1520*46AA\n")=="K,1,ARMED*7027\n");
    CHECK(f.ctrl.pulse(3)==1520 && f.ctrl.pulse(2)==1500);
    CHECK(f.feed("D")=="");
    CHECK(!f.ctrl.armed());
    CHECK(f.feed(",9*E900\n")=="K,9,DISARMED*B342\n");
}
static void order() {
    Fixture f;
    f.expect(pulse('A',1),"E,1,SYNC");
    f.expect("D,80","K,80,DISARMED");
    f.expect(pulse('P',81),"E,81,STATE");
    f.expect(pulse('A',81),"E,81,SYNC");
    f.arm();
    f.expect(pulse('A',2),"E,2,STATE");
    CHECK(!f.ctrl.armed());
    f.arm();
    f.expect(pulse('P',1),"E,1,SEQ");
    CHECK(!f.ctrl.armed());
    f.arm();
    f.expect(pulse('P',3),"E,3,SEQ");
    CHECK(!f.ctrl.armed());
    f.expect("D,65534","K,65534,DISARMED");
    f.pins.power_good = false;
    f.expect(pulse('A',65535),"K,65535,ARMED");
    f.pins.power_good = true;
    f.expect(pulse('P',0),"K,0,ARMED");
    f.expect("D,273","K,273,DISARMED");
}
static void ranges() {
    for (int limit : {1450,1550}) {
        Fixture f;
        f.expect("D,0","K,0,DISARMED");
        f.expect(pulse('A',1,limit),"K,1,ARMED");
    }
    for (int bad : {1449,1551}) {
        Fixture f;
        f.expect("D,0","K,0,DISARMED");
        f.expect(pulse('A',1,bad),"E,1,NEUTRAL");
        CHECK(!f.ctrl.armed());
    }
    for (int sign : {-1,1}) {
        Fixture f; f.arm();
        for (int i=1; i<=20; ++i) {
            f.advance(20);
            f.expect(pulse('P',i+1,1500+sign*20*i),"K,"+std::to_string(i+1)+",ARMED");
        }
        f.expect(pulse('P',22,1500+sign*401),"E,22,RANGE");
        CHECK(!f.ctrl.armed());
    }
    Fixture f; f.arm();
    f.expect("P,2,1510,1510,1510,1479","E,2,STEP");
    CHECK(!f.ctrl.driving());
    for (unsigned i=0; i<4; ++i) CHECK(f.ctrl.pulse(i)==1500);
}
static void faults() {
    for (auto member : {&e1::Inputs::local,&e1::Inputs::interlock_ok,&e1::Inputs::current_ok}) {
        Fixture f;
        f.pins.*member = false;
        f.expect("D,0","K,0,DISARMED");
        f.expect(pulse('A',1),"E,1,INTERLOCK");
        f.pins.*member = true;
        f.arm();
        f.pins.*member = false;
        f.advance(1);
        CHECK(!f.ctrl.armed());
        f.pins.*member = true;
        f.pins.power_good = false;
        f.expect(pulse('A',2),"E,2,INTERLOCK");
    }
    Fixture f; f.arm();
    f.pins.usb = false;
    f.advance(0);
    CHECK(!f.ctrl.armed());
    CHECK(f.feed(frame("D,0"))=="");
    f.pins.usb = true;
    f.pins.power_good = false;
    f.expect(pulse('A',1),"E,1,SYNC");
}
static void power_good() {
    Fixture f;
    f.expect("D,0","K,0,DISARMED");
    f.pins.power_good = true;
    f.expect(pulse('A',1),"E,1,POWER");
    f.pins.power_good = false;
    f.expect("D,0","K,0,DISARMED");
    f.expect(pulse('A',1),"K,1,ARMED");
    f.advance(14); CHECK(f.ctrl.armed() && !f.ctrl.driving());
    f.advance(1); CHECK(!f.ctrl.armed());
    f.expect(pulse('P',2),"E,2,POWER");
    f.arm();
    f.pins.power_good = false;
    f.advance(0);
    CHECK(!f.ctrl.armed() && !f.ctrl.driving());
}
static void deadlines() {
    Fixture f; f.now = UINT32_MAX - 100; f.arm();
    f.advance(199); CHECK(f.ctrl.armed());
    f.advance(1); CHECK(!f.ctrl.armed());
    f.expect(pulse('P',2),"E,2,TIMEOUT");
    f.arm();
    CHECK(f.feed("P,2,1500,")=="");
    f.advance(200);
    CHECK(!f.ctrl.armed());
    f.ctrl.reset();
    f.arm();
    for (int i=1; i<3000; ++i) {
        f.advance(20);
        f.expect(pulse('P',i+1),"K,"+std::to_string(i+1)+",ARMED");
    }
    f.advance(19); CHECK(f.ctrl.driving());
    f.advance(1); CHECK(!f.ctrl.armed());
    f.expect(pulse('P',3001),"E,3001,LIMIT");
    f.arm();
}
static void malformed() {
    for (auto text : {"","P,2,1500,,1500,1500","P,2,1500,1500,1500,1500,0",
                      "P,-2,1500,1500,1500,1500","A,65536","P,+2","P,2,NaN,1,2,3",
                      "D,", "D,65536","D,0,","B,22"}) {
        Fixture f; f.arm();
        CHECK(f.feed(frame(text)).rfind("E,",0)==0);
        CHECK(!f.ctrl.armed());
    }
    Fixture f; f.arm();
    CHECK(f.feed("P,2,1500,1500,1500,1500*0000\n")==frame("E,0,CRC"));
    CHECK(!f.ctrl.armed());
    CHECK(f.feed("D,65535*9aad\n")==frame("E,0,FORMAT"));
    f.arm();
    CHECK(f.feed(std::string(100,'D')+"\n")==frame("E,0,LONG"));
    CHECK(!f.ctrl.armed());
    f.arm();
    CHECK(f.feed(std::string(1,'\0'))==frame("E,0,FORMAT"));
    CHECK(!f.ctrl.armed());
    CHECK(f.feed("D,65535*9AAD\n")=="");
    f.expect(pulse('A',0),"E,0,SYNC");
}
static void burst() {
    Fixture f; f.arm(); e1::Slew out;
    CHECK(out.next(0,f.ctrl) && out.pulse(2)==1500);
    f.expect(pulse('P',2,1520),"K,2,ARMED");
    f.expect(pulse('P',3,1540),"K,3,ARMED");
    CHECK(!out.next(19999,f.ctrl));
    CHECK(out.next(20000,f.ctrl) && out.pulse(2)==1520);
    CHECK(out.next(40000,f.ctrl) && out.pulse(2)==1540);
    f.ctrl.reset();
    CHECK(!out.next(40001,f.ctrl));
}

int main() {
    wire(); order(); ranges(); faults(); power_good(); deadlines(); malformed(); burst();
    std::puts("8 suites passed: wire, order, ranges, faults, power-good, deadlines, malformed, burst");
}
