#include "framecheck/frame.hpp"

namespace framecheck {

std::uint16_t crc16(const std::uint8_t* data, std::size_t size) {
    std::uint16_t crc = 0xFFFF;
    for (std::size_t i = 0; i < size; ++i) {
        crc ^= static_cast<std::uint16_t>(data[i] << 8);
        for (int bit = 0; bit < 8; ++bit) {
            crc = static_cast<std::uint16_t>((crc & 0x8000) ? (crc << 1) ^ 0x1021 : crc << 1);
        }
    }
    return crc;
}

std::vector<std::uint8_t> encode(const Frame& frame) {
    if (frame.payload.size() > kMaxPayload) return {};
    std::vector<std::uint8_t> out{0xA5, 0x5A, frame.seq, frame.cmd,
                                  static_cast<std::uint8_t>(frame.payload.size())};
    out.insert(out.end(), frame.payload.begin(), frame.payload.end());
    const std::uint16_t crc = crc16(out.data() + 2, out.size() - 2);
    out.push_back(static_cast<std::uint8_t>(crc >> 8));
    out.push_back(static_cast<std::uint8_t>(crc & 0xFF));
    return out;
}

std::optional<Frame> decode(const std::vector<std::uint8_t>& bytes) {
    if (bytes.size() < 7 || bytes[0] != 0xA5 || bytes[1] != 0x5A) return std::nullopt;
    const std::size_t length = bytes[4];
    if (length > kMaxPayload || bytes.size() != length + 7) return std::nullopt;
    const std::uint16_t want = static_cast<std::uint16_t>((bytes[length + 5] << 8) | bytes[length + 6]);
    if (crc16(bytes.data() + 2, length + 3) != want) return std::nullopt;
    return Frame{bytes[2], bytes[3], {bytes.begin() + 5, bytes.begin() + 5 + static_cast<long>(length)}};
}

}  // namespace framecheck
