#include "gate/engine.hpp"

#include <algorithm>
#include <cmath>

namespace gate {

Layer* Document::find(std::string_view id) {
    auto it = std::ranges::find(layers, id, &Layer::id);
    return it == layers.end() ? nullptr : &*it;
}

Document sample_document() {
    Document d;
    d.layers = {
        {"photo", "image", "Background photo", "", "#31572c", 40, 150, 520, 380, 0, false, true},
        {"headline", "text", "Headline", "Night Market", "#ffffff", 40, 40, 520, 80, 56, false, true},
        {"date", "text", "Date line", "Saturdays, 6 to 11 pm", "#fca311", 40, 560, 520, 40, 28, false, true},
        {"note", "text", "Draft note", "Check the date with Sam", "#e5e5e5", 40, 620, 520, 30, 18, false, true},
        {"mark", "shape", "Brand mark", "", "#fca311", 500, 720, 60, 60, 0, true, true},
    };
    return d;
}

Json to_json(const Document& d) {
    Json layers = Json::array();
    for (const auto& l : d.layers)
        layers.push_back({{"id", l.id}, {"kind", l.kind}, {"name", l.name}, {"text", l.text}, {"color", l.color},
                          {"x", l.x}, {"y", l.y}, {"w", l.w}, {"h", l.h}, {"size", l.size},
                          {"locked", l.locked}, {"visible", l.visible}});
    return {{"width", d.width}, {"height", d.height}, {"background", d.background}, {"layers", layers}};
}

static double luminance(std::string_view hex) {
    auto nibble = [](char c) { return c <= '9' ? c - '0' : (c | 32) - 'a' + 10; };
    double out = 0;
    const double weight[] = {0.2126, 0.7152, 0.0722};
    for (int i = 0; i < 3; ++i) {
        double v = (nibble(hex[1 + 2 * i]) * 16 + nibble(hex[2 + 2 * i])) / 255.0;
        out += weight[i] * (v <= 0.04045 ? v / 12.92 : std::pow((v + 0.055) / 1.055, 2.4));
    }
    return out;
}

double contrast(std::string_view a, std::string_view b) {
    double x = luminance(a), y = luminance(b);
    return (std::max(x, y) + 0.05) / (std::min(x, y) + 0.05);
}

}
