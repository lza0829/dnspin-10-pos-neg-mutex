import React, { useEffect, useState } from "react";
import { api } from "../api.js";

// 寿期扫主写后广播：正/负缓存格、问询池、析情屏旁听刷新。
// 旁听只刷数据，偏阈水位（偏阈号/TTL灯）只在本页与析情屏同源呈现。
const 广播 = () => window.dispatchEvent(new CustomEvent("偏阈扫废"));

const 灯色 = (v) => (v ? "var(--青)" : "var(--线)");

export default function 寿期扫() {
  const [rows, setRows] = useState([]);
  const [g, setG] = useState(null);
  const [样张, set样张] = useState({ 证: [], 拒: [] });
  const [格号, set格号] = useState("");
  const [错, set错] = useState("");

  const 刷 = async () => {
    const [扫行, 概况] = await Promise.all([
      api("/api/列表/寿期扫"),
      api("/api/情概况"),
    ]);
    setRows(扫行);
    setG(概况);
  };
  const 刷样张 = (号) =>
    api(号 ? `/api/偏阈样张?格号=${encodeURIComponent(号)}` : "/api/偏阈样张")
      .then(set样张)
      .catch((e) => set错(e.message));

  useEffect(() => {
    刷().catch((e) => set错(e.message));
    刷样张("");
  }, []);

  const 扫 = async () => {
    set错("");
    try {
      await api("/api/扫废到期", { method: "POST", body: "{}" });
      广播();
      await Promise.all([刷(), 刷样张(格号.trim())]);
    } catch (e) {
      set错(e.message);
    }
  };
  const 重置 = async () => {
    set错("");
    try {
      await api("/api/重植TTL袋", { method: "POST", body: "{}" });
      广播();
      await 刷();
    } catch (e) {
      set错(e.message);
    }
  };

  // 扫次 -> 偏阈号，样张证行与格号同屏露出偏阈号
  const 偏阈映射 = Object.fromEntries(rows.map((r) => [r.扫次, r.偏阈号]));
  const 证列 = 样张.证[0] ? Object.keys(样张.证[0]) : [];
  const 拒列 = 样张.拒[0] ? Object.keys(样张.拒[0]) : [];

  return (
    <div className="卡">
      <h2>寿期扫</h2>
      <div className="行">
        <button className="珀" onClick={扫}>扫废到期</button>
        <button className="次" onClick={重置}>短长TTL分袋重置</button>
        <button className="次" onClick={() => 刷().catch((e) => set错(e.message))}>刷新</button>
      </div>
      {错 && <div className="错">{错}</div>}

      {g && (
        <ul className="徽">
          <li>
            <b style={{ color: 灯色(g.TTL灯) }}>{g.TTL灯 ? new Date(g.TTL灯 * 1000).toLocaleTimeString() : "未扫"}</b>
            <span>TTL灯（与扫次同源，非像素倒计时）</span>
          </li>
          <li><b>{g.扫次}</b><span>扫次</span></li>
          <li><b>{g.偏阈号 || "无"}</b><span>偏阈号</span></li>
          <li><b>{g.残格}</b><span>残格（清残前禁扫）</span></li>
        </ul>
      )}

      <table>
        <thead>
          <tr><th>扫次</th><th>偏阈号</th><th>废正</th><th>废负</th><th>扫时</th></tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.扫次}>
              <td>{r.扫次}</td>
              <td>{r.偏阈号}</td>
              <td>{r.废正}</td>
              <td>{r.废负}</td>
              <td>{new Date(r.扫时 * 1000).toLocaleTimeString()}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <h3>偏阈验收样张（废行绿证 / 红行）</h3>
      <div className="行">
        <input
          value={格号}
          placeholder="按格号过滤废行"
          onChange={(e) => set格号(e.target.value)}
        />
        <button className="次" onClick={() => 刷样张(格号.trim())}>按格号过滤</button>
        <button className="次" onClick={() => { set格号(""); 刷样张(""); }}>全部</button>
      </div>
      <p className="副">绿证四字段齐全：格号、TTL秒、扫时、证号；无证提前废绿即错。</p>
      <table>
        <thead>
          <tr>
            <th>证号</th><th>格号</th><th>偏阈号</th><th>格类</th><th>TTL秒</th><th>扫时</th><th>扫次</th>
          </tr>
        </thead>
        <tbody>
          {样张.证.map((z) => (
            <tr key={z.证号}>
              <td>{z.证号}</td>
              <td>{z.格号}</td>
              <td>{偏阈映射[z.扫次] || ""}</td>
              <td>{z.格类}</td>
              <td>{z.TTL秒}</td>
              <td>{new Date(z.扫时 * 1000).toLocaleTimeString()}</td>
              <td>{z.扫次}</td>
            </tr>
          ))}
          {!样张.证.length && (
            <tr><td colSpan={7}>无废行证（未到期禁扫，偏斜证栏空）</td></tr>
          )}
        </tbody>
      </table>
      <h3>红行（未到期 / 半写残格，可回翻）</h3>
      <table>
        <thead>
          <tr>{拒列.map((c) => <th key={c}>{c}</th>)}</tr>
        </thead>
        <tbody>
          {样张.拒.map((r) => (
            <tr key={r.拒号} style={{ color: "var(--危)" }}>
              {拒列.map((c) => <td key={c}>{String(r[c])}</td>)}
            </tr>
          ))}
          {!样张.拒.length && <tr><td colSpan={5}>无红行</td></tr>}
        </tbody>
      </table>
    </div>
  );
}
