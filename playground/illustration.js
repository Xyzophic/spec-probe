// A lattice of test inputs under the lens. Decorative, independent of the result map.
(() => {
  const el = document.querySelector("#art");
  const tile = (x, y, z = 0, opacity = 1) => {
    const a = 233 + (x - y) * 29, b = 28 + (x + y) * 14 - z;
    return `<g transform="translate(${a} ${b})" opacity="${opacity}">
      <path d="M-27 0 0 13 27 0v26L0 39l-27-13Z" fill="url(#side)"/>
      <path d="M0 13 27 0v26L0 39Z" fill="url(#edge)"/>
      <path d="M-27 0 0-13 27 0 0 13Z" fill="url(#top)"/>
      <path d="M0 13v26" fill="none"/>
    </g>`;
  };
  let blocks = "", guides = "";
  for (let i = -5; i <= 11; i++) {
    guides += `<path d="M${233+(i+5)*29} ${28+(i-5)*14}l-464 224 M${233-(i+5)*29} ${28+(i-5)*14}l464 224"/>`;
  }
  for (let i = 0; i <= 12; i++) {
    for (let x = 0; x <= 6; x++) {
      const y = i - x;
      if (y < 0 || y > 6 || x + y === 0 || (x === 6 && y === 0) ||
          (x === 0 && y === 6) || (x===1 && y===5) || (x===6 && y===5) ||
          (x===5 && y===1)) continue;
      blocks += tile(x,y,0,1);
    }
  }
  const dots = [[38,118],[116,27],[423,126],[202,237],[361,43],[438,208],[76,199]];
  el.innerHTML = `<svg viewBox="0 0 480 267" xmlns="http://www.w3.org/2000/svg" fill="none">
    <defs>
      <linearGradient id="side" x2=".35" y2="1"><stop stop-color="#eaf4ff"/><stop offset="1" stop-color="#b4d1ff"/></linearGradient>
      <linearGradient id="edge" x2=".4" y2="1"><stop stop-color="#b0ccff"/><stop offset="1" stop-color="#6b9aff"/></linearGradient>
      <linearGradient id="top" x2="1" y2="1"><stop stop-color="white"/><stop offset="1" stop-color="#dbeaff"/></linearGradient>
      <linearGradient id="metal" x2=".8" y2=".9"><stop stop-color="#4983ff"/><stop offset=".53" stop-color="#2053e9"/><stop offset="1" stop-color="#0b38c0"/></linearGradient>
      <linearGradient id="shine" x2="0" y2="1"><stop stop-color="#0f36a9"/><stop offset=".18" stop-color="#447fff"/><stop offset=".48" stop-color="#2661f6"/><stop offset=".85" stop-color="#1943cf"/><stop offset="1" stop-color="#102e97"/></linearGradient>
      <radialGradient id="glass"><stop stop-color="#fff" stop-opacity=".23"/><stop offset=".76" stop-color="#d2e7ff" stop-opacity=".38"/><stop offset="1" stop-color="#85bbff" stop-opacity=".8"/></radialGradient>
      <radialGradient id="fade"><stop offset=".48" stop-color="white"/><stop offset="1" stop-color="white" stop-opacity="0"/></radialGradient>
      <mask id="f"><ellipse cx="232" cy="144" rx="246" ry="132" fill="url(#fade)"/></mask>
      <filter id="blur" x="-30%" y="-75%" width="160%" height="260%"><feGaussianBlur stdDeviation="9"/></filter>
    </defs>
    <g stroke="#95b9fc" stroke-width=".9" stroke-dasharray="3 4" mask="url(#f)">${guides}</g>
    <g stroke="#6a98ef" stroke-width="1.3">${dots.map(([x,y])=>`<path d="M${x-4} ${y}h8m-4-4v8"/>`).join("")}</g>
    <ellipse cx="237" cy="168" rx="155" ry="50" fill="#759df9" opacity=".23" filter="url(#blur)"/>
    <g stroke="#4c85f9" stroke-width="1.1" stroke-linejoin="round">${blocks}${tile(-.25,5.6,18)}${tile(4.8,-.6,25)}</g>
    <g stroke="#5185f5" stroke-width="1.2" stroke-dasharray="4 4"><path d="M36 83 122 41l35 17 M369 101l59-29M104 186l-44 22M303 193l30 15"/></g>
    <g fill="#3566ed"><circle cx="36" cy="83" r="3"/><circle cx="60" cy="208" r="3"/><circle cx="428" cy="72" r="3"/></g>
    <path d="M320 168 399 236" stroke="#112a78" stroke-width="22" stroke-linecap="round" opacity=".17" filter="url(#blur)"/>
    <g transform="translate(259 104) rotate(40)">
      <rect x="65" y="-9" width="38" height="19" rx="3" fill="#bbd7ff" stroke="#0d37ac" stroke-width="2"/>
      <rect x="90" y="-14" width="111" height="29" rx="12" fill="url(#shine)" stroke="#1132a7" stroke-width="2"/>
      <path d="M101-13v27M108-13v27" stroke="#092d9b" stroke-width="2"/><path d="M100-9h87" stroke="#a3ceff" stroke-width="2" stroke-linecap="round"/>
    </g>
    <circle cx="259" cy="108" r="74" stroke="#173aa1" stroke-width="11"/>
    <circle cx="259" cy="103" r="72.5" fill="url(#glass)" stroke="#102f9f" stroke-width="13"/>
    <circle cx="259" cy="103" r="73" stroke="url(#metal)" stroke-width="10"/>
    <circle cx="259" cy="103" r="66" stroke="white" stroke-width="2.2"/>
    <path d="M193 70A74 74 0 0 1 279 32 M205 61a63 63 0 0 1 26-17" stroke="white" stroke-width="2.6" stroke-linecap="round"/>
    <g stroke="#d54a10" stroke-width="1.6" stroke-linejoin="round">
      <path fill="#ff9334" d="m220 86 39 19 39-19v38l-39 20-39-20Z"/>
      <path fill="#ff651b" d="m259 105 39-19v38l-39 20Z"/>
      <path fill="#ffc45b" d="m220 86 39-20 39 20-39 19Z"/>
    </g>
    <path d="m224 89 33 17v33m4-33 33-17" stroke="#fff6ca" stroke-width="2"/>
    <path d="M259 51v-9m39 22 8-8m-86 8-8-8" stroke="#ff7622" stroke-width="3.4" stroke-linecap="round"/>
  </svg>`;
})();
