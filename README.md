# CampusSecurity

张家港市永联村社区服务黑客松演示项目，覆盖两个命题：

1. **社区安防与文明行为巡查**：复用小区监控，AI 识别陌生车辆、贴广告、乱停车、楼道堆物
2. **固定点位在岗与现场行为**：复用校门监控，AI 识别保安离岗、玩手机、未到岗等异常

## 本地运行

```bash
npm install
npm run dev
```

依赖默认走国内镜像（`.npmrc` → `https://registry.npmmirror.com`）。

## 页面说明

- `/` 总览与命题对照
- `/patrol` 社区文明行为 AI 巡查台
- `/attendance` 校门保安异常行为 AI 识别台
