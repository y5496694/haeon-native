if (w.settings().yes("afterglow")) {
    using namespace afterglow;
    const auto amber = RGB(255, 179, 77), rust = RGB(255, 96, 46), ice = RGB(118, 218, 243);
    auto line = [&](float a, float b, float c, float d, COLORREF col, float pen = 1) {
        vector<POINT> xy{{x(a), x(b)}, {x(c), x(d)}};
        path(xy, col, pen);
    };
    auto diamondAt = [&](float a, float b, float size, COLORREF tint) {
        vector<POINT> p{{x(a), x(b - size)},
                        {x(a + size), x(b)},
                        {x(a), x(b + size)},
                        {x(a - size), x(b)},
                        {x(a), x(b - size)}};
        path(p, tint, 2.2f);
        block(a - 2, b - 2, a + 2, b + 2, tint);
    };
    int stage = s.integer("stage");
    bool driving = s.yes("motorOn"), alert = s.yes("alert"), map = s.yes("map"), finished = stage == 5;
    V pos = w.player.feet, goal = vec(s.at("goal"));
    auto gap = dist(pos - goal);
    auto laneName = pos.z < -84   ? "소하동"
                    : pos.x > 84  ? "동부 지구"
                    : pos.z > 84  ? "부두 거리"
                    : pos.x < -84 ? "서항동"
                                  : "해진로";
    auto number = [](int n) { return std::to_string(n); };
    auto two = [&](int n) { return number(100 + n).substr(1); };
    auto elapsed = [&](int ticks) { return two(ticks / 3600) + ":" + two(ticks / 60 % 60); };
    // Chapter marker and current assignment
    for (int k = 0; k < 3; k++)
        block(35 + k * 10, 36, 41 + k * 10, 53, k == 0 ? rust : amber, 6);
    text(78, 36, "A F T E R G L O W", 15, snow);
    line(214, 38, 214, 51, RGB(129, 147, 161));
    text(232, 36, finished ? "FREE RIDE" : "잔광   /   0" + number(stage + 1) + "   —   05", 15, amber);
    text(34, 62, w.objective, 25, snow);
    if (!finished && stage > 0)
        text(36, 102, number(int(gap + .5f)) + " m    ·    " + elapsed(s.integer("elapsed")), 17, ice);
    if (finished) text(36, 102, "₩ " + number(s.integer("payout")) + "       H   새 의뢰", 17, amber);
    text(W - 36, 33,
         string(laneName) + "    /    " + two((22 + w.frame / 216000) % 24) + ":" + two(w.frame / 3600 % 60),
         19, snow, 2);
    if (alert) {
        text(W - 36, 67, "추적 중", 18, red, 2);
        for (int k = 0; k < 10; k++)
            block(W - 215 + k * 18, 101, W - 200 + k * 18, 106,
                  k < s.num("risk") * 10 ? red : RGB(90, 113, 139), 2);
    } else
        text(W - 36, 62, "M   지도       P   도움말", 15, ice, 2);
    if (!w.paused && !map) {
        if (w.frame < w.messageUntil) text(mid, 88, w.message, 19, snow, 1);
        if (!w.prompt.empty()) {
            float off = w.prompt.size() > 19 ? 94.f : 68.f;
            block(mid - off, 699, mid + off, 737, RGB(12, 21, 29));
            block(mid - off, 699, mid - off + 4, 737, amber);
            text(mid, 706, w.prompt, 18, snow, 1);
        }
        if (driving) {
            float v = s.num("velocity");
            text(W - 91, 672, number(int(fabsf(v) * 3.6f + .5f)), 76, snow, 2, true);
            text(W - 37, 712, "km/h", 17, ice, 2);
            for (int i = 0; i < 28; i++)
                block(W - 228 + 7 * i, 755, W - 223 + 7 * i, 763,
                      i < s.num("rpm") / 262 ? (i >= 22 ? rust : amber) : RGB(76, 97, 114), 2);
            text(W - 38, 679, v < -.1f ? "R" : "D" + number(s.integer("gear", 1)), 23, amber, 2);
            text(W - 34, 631, s.yes("radioOff") ? "T    RADIO OFF" : "91.4   /   NEON FM", 15, snow, 2);
            text(mid, 764, "W S   가속 · 제동      A D   조향      SPACE   핸드브레이크      C   시점", 15,
                 snow, 1);
        } else
            text(mid, 764, "W A S D   이동      SHIFT   달리기      SPACE   점프      C   시점", 15, snow, 1);
        if (stage > 0 && stage < 5 && gap > 3) {
            Camera view = w.camera();
            V d = goal + up * (alert ? 3.2f : 2.05f) - view.eye;
            float z = dot(view.forward, d), tanY = tanf(view.fov * rad / 2);
            float xx = mid + 405 * dot(view.horizontal, d) / (std::max(.01f, z) * tanY);
            float yy = 405 - 405 * dot(view.vertical, d) / (std::max(.01f, z) * tanY);
            if (z < .1f) xx = dot(view.horizontal, d) < 0 ? 0 : W;
            xx = std::clamp(xx, 45.f, W - 45);
            yy = std::clamp(yy, 192.f, 564.f);
            if (xx == 45 || xx == W - 45) yy = 381;
            diamondAt(xx, yy, 12, amber);
            text(xx, yy - 36, number(int(gap)) + " m", 16, snow, 1);
        }
    }
    if (!w.paused) {
        float side = map ? 520.f : 166.f, X = map ? mid : 120.f, Y = map ? 397.f : 676.f;
        float r = side * .5f, scaleXY = map ? .963f : .808f;
        V origin = map ? V{} : pos;
        auto mx = [&](V p) { return X + (p.x - origin.x) * scaleXY; };
        auto my = [&](V p) { return Y + (p.z - origin.z) * scaleXY; };
        auto pt = [&](V p) { return POINT{x(mx(p)), x(my(p))}; };
        int saved = SaveDC(dc);
        auto clip = CreateRoundRectRgn(x(X - r), x(Y - r), x(X + r), x(Y + r), x(9), x(9));
        SelectClipRgn(dc, clip);
        DeleteObject(clip);
        block(X - r, Y - r, X + r, Y + r, RGB(11, 23, 34));
        for (int i = -3; i <= 3; i++) {
            float a = mx({84.f * i, 0, 0}), b = my({0, 0, 84.f * i});
            block(a - 7 * scaleXY, my({0, 0, -257}), a + 7 * scaleXY, my({0, 0, 257}), RGB(60, 78, 94));
            block(mx({-257, 0, 0}), b - 7 * scaleXY, mx({257, 0, 0}), b + 7 * scaleXY, RGB(60, 78, 94));
        }
        if (!finished && stage > 0) {
            vector<POINT> pts;
            for (auto p : pathTo(pos, goal))
                pts.push_back(pt(p));
            path(pts, amber, 3);
        }
        if (!driving) {
            V car = vec(s.at("car"));
            float a = mx(car), b = my(car);
            block(a - 4, b - 4, a + 4, b + 4, ice);
        }
        if (alert) diamondAt(mx(vec(s.at("patrol"))), my(vec(s.at("patrol"))), 7, red);
        if (gap > 5 && !finished)
            diamondAt(std::clamp(mx(goal), X - r + 9, X + r - 9), std::clamp(my(goal), Y - r + 9, Y + r - 9), 7,
                      amber);
        float ax = mx(pos), ay = my(pos);
        auto arrow = [&](float a, float b) {
            auto p = heading(driving ? s.num("bearing") : w.yaw) * V{a, 0, b};
            return POINT{x(ax + p.x), x(ay + p.z)};
        };
        POINT ar[] = {arrow(0, -10), arrow(-7, 7), arrow(0, 4), arrow(7, 7)};
        auto brush = CreateSolidBrush(snow);
        auto old = SelectObject(dc, brush);
        Polygon(dc, ar, 4);
        SelectObject(dc, old);
        DeleteObject(brush);
        RestoreDC(dc, saved);
        line(X - r + 5, Y + r + 6, X + r - 5, Y + r + 6, ice, 2);
        text(X - r + 7, Y - r + 5, "N", 14, snow);
        if (map) {
            text(mid, 91, "해진시    /    M   지도 닫기", 21, snow, 1);
            text(mid, 687, "◆  목적지       ■  차량       ▲  현재 위치", 17, snow, 1);
        }
    } else {
        text(mid, 131, "잔광    /    일시 정지", 32, amber, 1);
        text(mid, 202, "폐쇄 직전의 항구에서 사라진 제보 영상을 되찾아라.", 21, snow, 1);
        text(mid, 241, "보관함과 은신처는 차에서 내려 접근하세요. 중계기는 차로 통과하세요.", 17, ice, 1);
        int row = 0;
        for (auto label : {"W A S D     이동 · 운전      /      마우스     시점 회전",
                           "E     승하차 · 상호작용      /      SHIFT     달리기",
                           "SPACE     점프 · 핸드브레이크      /      Q     차량 복귀",
                           "M     지도      /      C     시점      /      T     라디오",
                           "F5     저장      /      F9     불러오기      /      R     처음부터",
                           "F1     화면 표시      /      ESC     마우스 해제 후 종료"})
            text(mid, 311.f + row++ * 45, label, 19, snow, 1);
        text(mid, 642, "P    계속하기", 22, amber, 1);
    }
    GdiFlush();
    for (int y = 0; y < height; y++) {
        float fade = sat(1 - std::min(y, height - y) / (206.f * scale));
        float base = w.paused ? .84f : map ? .7f : fade * fade * .64f;
        for (int i = 0; i < width; i++) {
            auto& pixel = bits[y * width + i];
            unsigned lum = std::max({pixel & 255, (pixel >> 8) & 255, (pixel >> 16) & 255});
            unsigned alpha = std::max((unsigned)(base * 255), lum > 0 ? std::min(255u, 174 + lum) : 0u);
            pixel = (pixel & 0xffffffu) | (alpha << 24);
        }
    }
    return bits;
}
