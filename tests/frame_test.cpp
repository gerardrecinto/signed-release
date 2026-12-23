// Checks the C++ codec against the vectors the Python package also uses.
#include <cstdio>
#include <fstream>
#include <string>

#include "framecheck/frame.hpp"

#define CHECK(x) \
    do { \
        if (!(x)) { \
            std::fprintf(stderr, "failed: %s (line %d)\n", #x, __LINE__); \
            return 1; \
        } \
    } while (0)

int main(int argc, char** argv) {
    CHECK(argc == 2);
    const std::uint8_t check[] = {'1', '2', '3', '4', '5', '6', '7', '8', '9'};
    CHECK(framecheck::crc16(check, sizeof check) == 0x29B1);

    std::ifstream file(argv[1]);
    CHECK(file.good());
    unsigned seq = 0, cmd = 0;
    std::string payload, hex;
    int rows = 0;
    while (file >> seq >> cmd >> payload >> hex) {
        framecheck::Frame frame{static_cast<std::uint8_t>(seq), static_cast<std::uint8_t>(cmd), {}};
        for (std::size_t i = 0; payload != "-" && i < payload.size(); i += 2)
            frame.payload.push_back(static_cast<std::uint8_t>(std::stoi(payload.substr(i, 2), nullptr, 16)));
        std::vector<std::uint8_t> want;
        for (std::size_t i = 0; i < hex.size(); i += 2)
            want.push_back(static_cast<std::uint8_t>(std::stoi(hex.substr(i, 2), nullptr, 16)));
        CHECK(framecheck::encode(frame) == want);
        const auto back = framecheck::decode(want);
        CHECK(back && back->seq == frame.seq && back->cmd == frame.cmd && back->payload == frame.payload);
        for (std::size_t i = 0; i < want.size() * 8; ++i) {  // every single bit flip is rejected
            auto bad = want;
            bad[i / 8] ^= static_cast<std::uint8_t>(1u << (i % 8));
            CHECK(!framecheck::decode(bad));
        }
        ++rows;
    }
    CHECK(rows == 4);
    CHECK(framecheck::encode({0, 0, std::vector<std::uint8_t>(33)}).empty());
    std::puts("ok");
    return 0;
}
