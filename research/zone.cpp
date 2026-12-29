// Small independent native implementation for paired, bounced LBW cases.
#include <algorithm>
#include <cmath>
#include <iostream>
#include <string>

int main() {
    double width, height, radius, x, z, pitch, impact, distance, length;
    bool attempted, was_out;
    while (std::cin >> width >> height >> radius >> x >> z >> pitch >> impact
                    >> distance >> length >> attempted >> was_out) {
        const double dx = x - std::clamp(x, -width, width);
        const double dz = z - std::clamp(z, 0., height);
        const double error = std::hypot(dx, dz);
        const auto zone = error == 0 ? "hitting" : error > radius ? "missing" : "umpire's call";
        const bool outside = std::abs(impact) > width;
        const bool exempt = !attempted && impact > 0;
        const bool ruled_out = pitch < -width || error > radius ||
            (std::abs(impact) > width + radius && !exempt);
        const bool keep = error > 0 || (outside && !exempt) ||
            (!outside && (distance >= 3 || (distance > 2.5 && length < .4)));
        std::cout << zone << "|" << (!ruled_out && (was_out || !keep) ? "out" : "not out") << "\n";
    }
    return std::cin.eof() ? 0 : 1;
}
