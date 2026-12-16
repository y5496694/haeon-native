#pragma once
#include <string>
namespace hn::mobile {
void boot(const std::string& gameFolder, const std::string& saveFile);
std::string frame(int width, int height, double seconds, float side, float forward, float pitchDelta,
                  float yawDelta, int buttons);
std::string endpoint();
std::string upload();
void receive(const std::string& raw);
void save();
std::string bindings();
std::string audio();
} // namespace hn::mobile
