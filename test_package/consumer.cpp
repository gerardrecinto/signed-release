#include "framecheck/frame.hpp"

int main() { return framecheck::decode(framecheck::encode({1, 2, {}})) ? 0 : 1; }
