import { useAppStore } from '../store/AppStore'

export function Settings() {
  const { settings, updateSettings, staff, cameras, resetData } = useAppStore()

  return (
    <div className="stack">
      <section className="split-2">
        <div className="panel">
          <div className="panel-head">
            <div>
              <h2>识别规则</h2>
              <p>按企业现场容忍度调整，降低误报或漏报</p>
            </div>
          </div>

          <label className="field">
            <span>文明行为告警置信度阈值（{Math.round(settings.civilityConfidence * 100)}%）</span>
            <input
              type="range"
              min={0.7}
              max={0.98}
              step={0.01}
              value={settings.civilityConfidence}
              onChange={(e) =>
                updateSettings({ civilityConfidence: Number(e.target.value) })
              }
            />
          </label>

          <label className="field">
            <span>离岗判定时长（秒）：{settings.awaySeconds}</span>
            <input
              type="range"
              min={30}
              max={300}
              step={10}
              value={settings.awaySeconds}
              onChange={(e) => updateSettings({ awaySeconds: Number(e.target.value) })}
            />
          </label>

          <label className="field">
            <span>玩手机判定时长（秒）：{settings.phoneSeconds}</span>
            <input
              type="range"
              min={30}
              max={300}
              step={10}
              value={settings.phoneSeconds}
              onChange={(e) => updateSettings({ phoneSeconds: Number(e.target.value) })}
            />
          </label>

          <label className="field">
            <span>未到岗判定时长（分钟）：{settings.missingMinutes}</span>
            <input
              type="range"
              min={3}
              max={30}
              step={1}
              value={settings.missingMinutes}
              onChange={(e) => updateSettings({ missingMinutes: Number(e.target.value) })}
            />
          </label>

          <label className="check">
            <input
              type="checkbox"
              checked={settings.autoDispatch}
              onChange={(e) => updateSettings({ autoDispatch: e.target.checked })}
            />
            文明巡查高置信度事件自动派给在勤安保
          </label>

          <label className="check">
            <input
              type="checkbox"
              checked={settings.liveFeed}
              onChange={(e) => updateSettings({ liveFeed: e.target.checked })}
            />
            启用 AI 实时事件接入（演示环境会定时推送新事件）
          </label>
        </div>

        <div className="panel">
          <div className="panel-head">
            <div>
              <h2>值班人员</h2>
              <p>派单与告警通知对象</p>
            </div>
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>姓名</th>
                  <th>岗位</th>
                  <th>责任片区</th>
                  <th>电话</th>
                  <th>状态</th>
                </tr>
              </thead>
              <tbody>
                {staff.map((s) => (
                  <tr key={s.id}>
                    <td>{s.name}</td>
                    <td>{s.role}</td>
                    <td>{s.area}</td>
                    <td>{s.phone}</td>
                    <td>
                      <span className={`tag ${s.onDuty ? 'ok' : 'muted'}`}>
                        {s.onDuty ? '在勤' : '休息'}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </section>

      <section className="panel">
        <div className="panel-head">
          <div>
            <h2>已接入监控</h2>
            <p>复用小区 / 学校现有摄像头，无需额外安装</p>
          </div>
          <button type="button" className="btn ghost" onClick={resetData}>
            重置业务数据
          </button>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>摄像头</th>
                <th>区域</th>
                <th>状态</th>
                <th>用途</th>
              </tr>
            </thead>
            <tbody>
              {cameras.map((c) => (
                <tr key={c.id}>
                  <td>{c.name}</td>
                  <td>{c.area}</td>
                  <td>
                    <span className={`tag ${c.online ? 'ok' : 'danger'}`}>
                      {c.online ? '在线' : '离线'}
                    </span>
                  </td>
                  <td>文明行为识别</td>
                </tr>
              ))}
              <tr>
                <td>各校门枪机 / 球机</td>
                <td>永联实验小学等 4 校</td>
                <td>
                  <span className="tag ok">在线</span>
                </td>
                <td>保安在岗 / 行为识别</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </div>
  )
}
