import React, { useEffect, useState } from "react";
import { api } from "../api.js";

export default function 析情屏() {
  const [g, setG] = useState(null);
  const [错, set错] = useState("");
  const 刷 = () => api("/api/情概况").then(setG).catch((e) => set错(e.message));
  useEffect(() => {
    刷();
    // 析情屏旁听寿期扫：TTL灯与寿期扫同刷，数据源同为寿期扫末扫行
    const 旁听 = () => 刷();
    window.addEventListener("偏阈扫废", 旁听);
    return () => window.removeEventListener("偏阈扫废", 旁听);
  }, []);
  const 跑 = async (path) => {
    set错("");
    try {
      await api(path, { method: "POST", body: "{}" });
      await 刷();
    } catch (e) { set错(e.message); }
  };
  return (
    <div className="卡">
      <p className="英雄">析钉</p>
      <p className="副">查询入池，正负缓存落格，寿期扫废，权威回填对拍。</p>
      <div className="行">
        <button className="珀" onClick={() => 跑("/api/清场归零")}>清场归零</button>
        <button onClick={() => 跑("/api/灌一撮问询")}>灌一撮问询</button>
        <button className="次" onClick={刷}>刷新</button>
      </div>
      {错 && <div className="错">{错}</div>}
      {g && (
        <ul className="徽">
          <li><b>{g.问询}</b><span>问询</span></li>
          <li><b>{g.正活}</b><span>正格活</span></li>
          <li><b>{g.负活}</b><span>负格活</span></li>
          <li><b>{g.命中}</b><span>命中账</span></li>
          <li><b>{g.权威开}</b><span>权威开</span></li>
          <li><b>{g.空桩}</b><span>空桩</span></li>
          <li><b>{g.扫次}</b><span>扫次（寿期扫同源）</span></li>
          <li><b>{g.偏阈号 || "无"}</b><span>偏阈号</span></li>
          <li>
            <b style={{ color: g.TTL灯 ? "var(--青)" : "var(--线)" }}>
              {g.TTL灯 ? new Date(g.TTL灯 * 1000).toLocaleTimeString() : "未扫"}
            </b>
            <span>TTL灯（非像素倒计时）</span>
          </li>
          <li><b>{g.残格}</b><span>残格</span></li>
        </ul>
      )}
    </div>
  );
}
