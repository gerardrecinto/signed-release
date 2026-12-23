// Wire format: A5 5A | seq | cmd | len | payload (0..32) | crc16 (big endian)
// CRC-16/CCITT-FALSE over seq through the end of the payload.
#pragma once
#include <cstddef>
#include <cstdint>
#include <optional>
#include <vector>

namespace framecheck {

constexpr std::size_t kMaxPayload = 32;

struct Frame {
    std::uint8_t seq = 0;
    std::uint8_t cmd = 0;
    std::vector<std::uint8_t> payload;
};

std::uint16_t crc16(const std::uint8_t* data, std::size_t size);

// Returns an empty vector when the payload is over kMaxPayload.
std::vector<std::uint8_t> encode(const Frame& frame);

// Returns nothing on a short, oversized, mislabelled or corrupted frame.
std::optional<Frame> decode(const std::vector<std::uint8_t>& bytes);

}  // namespace framecheck
