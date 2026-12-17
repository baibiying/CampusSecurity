import { useState, type FormEvent } from 'react'
import { defaultAccount, demoPassword, identities, matchLogin, type Identity, type ViewRole } from './month'

export function Login({ onLogin }: { onLogin: (role: ViewRole) => void }) {
  const [picked, setPicked] = useState<Identity>('保安')
  const [account, setAccount] = useState(() => defaultAccount('保安'))
  const [password, setPassword] = useState(demoPassword)
  const [error, setError] = useState('')

  const choose = (identity: Identity) => {
    setPicked(identity)
    setAccount(defaultAccount(identity))
    setPassword(demoPassword)
    setError('')
  }

  const submit = (event: FormEvent) => {
    event.preventDefault()
    const person = matchLogin(picked, account, password)
    if (!person) {
      setError(picked === '保安' ? '保安账号是张三、李四或王五，密码是 123456。' : '账号或密码不对。')
      return
    }
    onLogin(person)
  }

  return (
    <div className="login-page">
      <form className="login-card" onSubmit={submit}>
        <a className="planning-back" href="/camera-planning/index.html">
          <span aria-hidden="true">←</span> 返回选址
        </a>
        <h1>校园安防实况</h1>
        <fieldset>
          <legend>身份</legend>
          <div className="login-roles">
            {identities.map((identity) => (
              <label key={identity} className={picked === identity ? 'on' : ''}>
                <input type="radio" name="role" checked={picked === identity} onChange={() => choose(identity)} />
                {identity}
              </label>
            ))}
          </div>
        </fieldset>
        <label className="login-field" htmlFor="login-account">
          账号
          <input
            id="login-account"
            name="account"
            autoComplete="username"
            value={account}
            onChange={(event) => setAccount(event.target.value)}
          />
        </label>
        <label className="login-field" htmlFor="login-password">
          密码
          <input
            id="login-password"
            name="password"
            autoComplete="current-password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
        </label>
        <p className="login-error" role="alert">
          {error}
        </p>
        <button type="submit">登录</button>
        <p className="login-hint">保安账号是张三、李四或王五，默认张三。学校安全负责人的账号是「学校安全负责人」。密码都是 123456。</p>
      </form>
    </div>
  )
}
