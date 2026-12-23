// frametool encode SEQ CMD [PAYLOAD_HEX]  -> frame as hex
// frametool decode FRAME_HEX              -> "seq cmd payload", exit 1 if rejected
#include <cstdio>
#include <string>

#include "framecheck/frame.hpp"

namespace {

int nibble(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

bool from_hex(const std::string& text, std::vector<std::uint8_t>& out) {
    if (text.size() % 2 != 0) return false;
    for (std::size_t i = 0; i < text.size(); i += 2) {
        const int high = nibble(text[i]);
        const int low = nibble(text[i + 1]);
        if (high < 0 || low < 0) return false;
        out.push_back(static_cast<std::uint8_t>(high * 16 + low));
    }
    return true;
}

bool byte_arg(const char* text, std::uint8_t& out) {
    try {
        std::size_t used = 0;
        const int value = std::stoi(text, &used, 0);
        if (text[used] != '\0' || value < 0 || value > 255) return false;
        out = static_cast<std::uint8_t>(value);
        return true;
    } catch (const std::exception&) {
        return false;
    }
}

int usage() {
    std::fputs("usage: frametool encode SEQ CMD [PAYLOAD_HEX]\n       frametool decode FRAME_HEX\n", stderr);
    return 2;
}

}  // namespace

int main(int argc, char** argv) {
    const std::string mode = argc > 1 ? argv[1] : "";
    if (mode == "encode" && (argc == 4 || argc == 5)) {
        framecheck::Frame frame;
        if (!byte_arg(argv[2], frame.seq) || !byte_arg(argv[3], frame.cmd)) return usage();
        if (argc == 5 && !from_hex(argv[4], frame.payload)) return usage();
        const auto bytes = framecheck::encode(frame);
        if (bytes.empty()) {
            std::fputs("payload is over 32 bytes\n", stderr);
            return 2;
        }
        for (auto b : bytes) std::printf("%02x", b);
        std::printf("\n");
        return 0;
    }
    if (mode == "decode" && argc == 3) {
        std::vector<std::uint8_t> bytes;
        if (!from_hex(argv[2], bytes)) return usage();
        const auto frame = framecheck::decode(bytes);
        if (!frame) {
            std::fputs("rejected: bad header, length or CRC\n", stderr);
            return 1;
        }
        std::printf("%u %u ", frame->seq, frame->cmd);
        for (auto b : frame->payload) std::printf("%02x", b);
        std::printf("\n");
        return 0;
    }
    return usage();
}
