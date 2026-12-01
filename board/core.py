# core.py - the numbers: usage, countdowns, staleness, "in use", alerts. No display code.
import time

SESSION = 0
WEEK = 1
STALE_S = 15 * 60
RISE_S = 5 * 60
RESET_JUMP_S = 10 * 60
THRESHOLDS = (80, 95)


class Core:
    def __init__(self, leds_on):
        self.pct = [0.0, 0.0]
        self.secs = [-1, -1]      # seconds to reset at t_upd, -1 = no active window
        self.t_upd = 0.0
        self.t_last = None        # time of last valid line (None = waiting)
        self.rise_until = -1.0
        self.alerted = [0, 0]     # highest threshold already alerted per metric
        self.show_time_left = False
        self.view = SESSION       # LED version only
        self.sound_on = True
        self.leds_on = leds_on
        self.events = []

    # ---- state queries ----
    @property
    def waiting(self):
        return self.t_last is None

    def left(self, m, now):
        s = self.secs[m]
        if s < 0:
            return -1
        r = s - (now - self.t_upd)
        return r if r > 0 else 0

    def age_min(self, now):
        if self.t_last is None:
            return 0
        return int((now - self.t_last) // 60)

    def stale(self, now):
        return self.t_last is not None and now - self.t_last >= STALE_S

    def rising(self, now):
        return now < self.rise_until and not self.stale(now)

    def limit(self, m):
        return self.pct[m] >= 100

    # ---- data from the PC ----
    def update(self, s_pct, w_pct, s_secs, w_secs, now):
        first = self.t_last is None
        new_p = (s_pct, w_pct)
        new_s = (s_secs, w_secs)
        for m in (SESSION, WEEK):
            s = new_s[m]
            p = new_p[m] if s >= 0 else 0.0
            p = 100.0 if p > 100 else (0.0 if p < 0 else p)
            if first:
                self.alerted[m] = 95 if p >= 95 else (80 if p >= 80 else 0)
            else:
                old_left = self.left(m, now)
                if s >= 0 and (old_left < 0 or s - old_left > RESET_JUMP_S):
                    self.alerted[m] = 0  # window reset: re-arm
                if p > self.pct[m] + 0.001:
                    self.rise_until = now + RISE_S
                hit = 0
                for th in THRESHOLDS:
                    if p >= th and self.alerted[m] < th:
                        hit = th
                if hit:
                    self.alerted[m] = hit
                    self.events.append(("alert", m, hit))
            self.pct[m] = p
            self.secs[m] = s
        self.t_upd = now
        self.t_last = now

    # ---- user actions ----
    def set_time_left(self, v):
        if v != self.show_time_left:
            self.show_time_left = v
            self.events.append(("time_left", v))

    def set_sound(self, v):
        self.sound_on = v
        self.events.append(("sound", v))

    def toggle_leds(self):
        self.leds_on = not self.leds_on
        self.events.append(("leds", self.leds_on))

    def toggle_view(self):
        self.view = WEEK if self.view == SESSION else SESSION
        self.events.append(("view", self.view))

    def pop_events(self):
        e = self.events
        self.events = []
        return e
