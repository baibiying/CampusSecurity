"""把握：一件事像不像真的，0 到 100。看得越像、越久，加得越多；不像了就往下减。

级别由把握定：满 30 是三级，满 60 是二级，满 85 是一级（1 最急）。每种事有封顶，比如离岗再确定也只到三级。

    sure = Confidence("fire")
    level = sure.see(0.8, 1.0)      # 这 1 秒里看着有八成像；看不清时传 None
    level = sure.answer(True)       # 人看过了：True 是真的，锁在最高；False 是误报或处理完，清零

数字都是初始值，用模拟数据调的。换识别模型，分数的意思会变，要重调。
"""
LEVELS = ((85, 1), (60, 2), (30, 3))
SLACK = 15          # 降级要多退这么多，免得在线上来回跳

# 完全像时几秒从 0 加到 100；完全不像时几秒从 100 减到 0；最高到几级
KINDS = {
    "fire": (5, 20, 1),
    "climb": (1.5, 60, 2),      # 翻墙一两秒就过去了，要加得快、减得慢
    "crowd": (12, 30, 2),
    "stampede": (4, 60, 1),
    "away": (400, 30, 3),       # 两分钟左右到三级
    "phone": (240, 100, 3),
}


class Confidence:
    def __init__(self, kind):
        self.up, self.down, self.top = KINDS[kind]
        self.value, self.level = 0.0, None
        self.mean, self.span = 0.0, 0.0     # 从开始像到现在，平均有多像
        self.real = False                   # 人确认过是真的，把握就不再变

    def see(self, like, seconds):
        """like 是这段时间里有多像，0 到 1；0.5 是说不准，不加不减。"""
        if self.real or like is None:       # 看不清不等于没事：把握停住不动
            return self.level
        like = min(1, max(0, like))
        push = (like - .5) * 2
        if self.value == 0 and push <= 0:
            self.span = 0.0
            return self.settle()
        self.span = min(self.up, self.span + seconds)
        self.mean += (like - self.mean) * min(1, seconds / self.span)
        new = self.value + push * 100 * seconds / (self.up if push > 0 else self.down)
        # 看得再久，把握也不会涨过平均有多像。一直只有六成像的，到不了一级；已经更高的，不因为这个往下掉
        self.value = max(self.value, min(new, 100 * max(self.mean, .5), 100.0)) if push > 0 else max(0.0, new)
        return self.settle()

    def settle(self):
        new = next((n for line, n in LEVELS if self.value >= line), None)
        if new is not None:
            new = max(new, self.top)
        if self.level is not None and (new is None or new > self.level):
            line = next(x for x, n in LEVELS if n == self.level)
            if self.level == 1 or self.value > line - SLACK:
                new = self.level            # 一级不会自己降，要人看过才能关
        self.level = new
        return new

    def answer(self, real):
        """人说了算：是真的，直接到顶并锁住；误报或处理完，清零重新看。"""
        self.real = real
        self.value, self.level, self.span = (100.0, self.top, 0.0) if real else (0.0, None, 0.0)
        return self.level
