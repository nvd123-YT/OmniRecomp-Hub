#include "ps2_ee_kernel.hpp"
#include <chrono>

namespace ps2 {

EeKernel::EeKernel() : semas_(128) {
    qpc_boot_ = std::chrono::steady_clock::now().time_since_epoch().count();
    qpc_freq_ = static_cast<int64_t>(std::chrono::steady_clock::period::den) /
                static_cast<int64_t>(std::chrono::steady_clock::period::num);
    if (qpc_freq_ <= 0) qpc_freq_ = 1000000000LL;
}

uint32_t EeKernel::cop0_count() const {
    const auto now = std::chrono::steady_clock::now().time_since_epoch().count();
    const double seconds = static_cast<double>(now - qpc_boot_) /
                           static_cast<double>(qpc_freq_);
    return static_cast<uint32_t>(seconds * 294912000.0);
}

uint32_t EeKernel::read_timer_or_intc(uint32_t addr) {
    if (addr >= 0x10000000u && addr < 0x10002000u) {
        const uint32_t c = cop0_count();
        return ((addr & 0xFu) == 0u) ? (c >> 8) : 0x00000080u;
    }
    if (addr == 0x1000F000u) {
        intc_stat_ |= 4u;
        return intc_stat_;
    }
    if (addr == 0x1000F010u) return intc_mask_;
    return 0u;
}

void EeKernel::write_timer_or_intc(uint32_t addr, uint32_t val) {
    if (addr == 0x1000F000u) intc_stat_ &= ~val;
    else if (addr == 0x1000F010u) intc_mask_ ^= val;
}

int EeKernel::add_intc_handler(int cause, uint32_t handler_pc, uint32_t gp, uint32_t arg) {
    IntcHandler h;
    h.id = next_hid_++;
    h.cause = cause;
    h.pc = handler_pc;
    h.gp = gp;
    h.arg = arg;
    h.active = true;
    handlers_.push_back(h);
    return h.id;
}

void EeKernel::remove_intc_handler(int cause, int hid) {
    for (auto& h : handlers_) {
        if (h.active && h.cause == cause && h.id == hid) h.active = false;
    }
}

void EeKernel::fire_vblank(const IntcCallbackFn& invoker) {
    intc_stat_ |= 4u;
    if (!invoker) return;
    for (size_t i = 0; i < handlers_.size(); ++i) {
        if (handlers_[i].active && (handlers_[i].cause == 2 || handlers_[i].cause == 3)) {
            invoker(handlers_[i].pc, handlers_[i].arg);
        }
    }
}

int EeKernel::create_sema(int init_count, int max_count) {
    for (int i = 1; i < static_cast<int>(semas_.size()); ++i) {
        if (!semas_[i].active) {
            semas_[i].active = true;
            semas_[i].count = init_count;
            semas_[i].max_count = (max_count > 0) ? max_count : 1;
            return i;
        }
    }
    return -1;
}

int EeKernel::delete_sema(int sid) {
    if (sid > 0 && sid < static_cast<int>(semas_.size()) && semas_[sid].active) {
        semas_[sid].active = false;
        return sid;
    }
    return -1;
}

int EeKernel::signal_sema(int sid) {
    if (sid > 0 && sid < static_cast<int>(semas_.size()) && semas_[sid].active) {
        if (semas_[sid].count < semas_[sid].max_count) ++semas_[sid].count;
        return sid;
    }
    return -1;
}

int EeKernel::wait_sema(int sid) {
    if (sid > 0 && sid < static_cast<int>(semas_.size()) && semas_[sid].active) {
        if (semas_[sid].count > 0) --semas_[sid].count;
        return sid;
    }
    return -1;
}

int EeKernel::poll_sema(int sid) {
    if (sid > 0 && sid < static_cast<int>(semas_.size()) && semas_[sid].active && semas_[sid].count > 0) {
        --semas_[sid].count;
        return sid;
    }
    return -1;
}

} // namespace ps2
