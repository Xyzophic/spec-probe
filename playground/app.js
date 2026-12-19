(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const shapes = {
    wallet: "M20 8H5a2 2 0 0 1 0-4h13v4M3 6v12a2 2 0 0 0 2 2h16V8h-2m2 4h-5a2 2 0 0 0 0 4h5",
    truck: "M3 17H2V5h12v12H8m6-9h4l4 5v4h-2m-4 0h-2M8 17a2 2 0 1 1-4 0 2 2 0 0 1 4 0m12 0a2 2 0 1 1-4 0 2 2 0 0 1 4 0",
    trophy: "M7 3h10v6a5 5 0 0 1-10 0ZM7 5H3v2a5 5 0 0 0 5 5M17 5h4v2a5 5 0 0 1-5 5m-4 2v4m-5 3h10m-8 0 1-3h4l1 3",
    clock: "M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0M12 6v6l4 2",
    reset: "M3 4v6h6M3 10a9 9 0 1 1 2 8",
    info: "M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0M12 11v5M12 8v.2",
    scan: "M3 8V5a2 2 0 0 1 2-2h3m8 0h3a2 2 0 0 1 2 2v3m0 8v3a2 2 0 0 1-2 2h-3m-8 0H5a2 2 0 0 1-2-2v-3M3 12h18",
    check: "m5 12 5 5 9-10", fail:"m6 6 12 12M6 18 18 6",
    edit:"M4 16 16 4a3 3 0 0 1 4 4L8 20l-5 1ZM14 6l4 4",
    plus:"M5 12h14M12 5v14", terminal:"m4 6 6 6-6 6m9 0h7",
    shield:"M12 2 4 5v7q0 6 8 10 8-4 8-10V5ZM8 12l3 3 5-6",
    grid:"M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
    link:"M9 15l6-6m-4-2 3-3a4.3 4.3 0 0 1 6 6l-3 3m-4 4-3 3a4.3 4.3 0 0 1-6-6l3-3",
    bot:"M4 7h16v13H4zM1 12v3m22-3v3M9 12v2m6-2v2M12 7V3H9",
    plug:"M8 3v5m8-5v5M5 8h14m-2 0v4a5 5 0 0 1-10 0V8m5 9v4",
    branch:"M6 3v14m2 0c9 0 10-4 10-9M9 19a3 3 0 1 1-6 0 3 3 0 0 1 6 0M21 5a3 3 0 1 1-6 0 3 3 0 0 1 6 0",
    download:"M12 2v13m-5-5 5 5 5-5M4 16v5h16v-5",
    tests:"M7 4h14M7 12h14M7 20h14M3 4h.1M3 12h.1M3 20h.1",
    alert:"M12 3 2 21h20ZM12 9v4m0 3v.5"
  };
  function icon(name) {
    return '<i aria-hidden="true"><svg viewBox="0 0 24 24" stroke="currentColor" stroke-linecap="round" stroke-width="1.8" stroke-linejoin="round" fill="none"><path d="'+shapes[name]+'"/></svg></i>';
  }
  document.querySelectorAll("i[data-icon]").forEach(el=>el.outerHTML=icon(el.dataset.icon));
  const cases = [ProbeCases.find(c=>c.slug==="retry"), ...ProbeCases.filter(c=>c.slug!=="retry"), {slug:"custom",icon:"plus",title:"Custom rule",
    brief:"Compare two rules of your own. Inputs x and y and the output result are whole numbers from 0 to 255.",
    draft:"(x <= result) && (y <= result)",expected:"result == specs.larger x y",
    names:["Input x","Input y","Output"]}];
  const invitations = {
    retry:"Three tests pass. Exactly one pair out of 65,536 breaks the retry rule. Can you find it before the checker does?",
    withdrawal:"Three tests pass. Can you find a withdrawal where the machine could pay the wrong amount?",
    shipping:"Three shipping tests pass. Can you find an order that could ship both free and for a fee?",
    scores:"Three sample matches pass. Can you find two scores where the rule has no legal answer?",
    expiry:"Three pass checks look right. When does this rule admit someone it should turn away?"
  };
  const summaries = {
    retry:"Use the local limit if it’s positive. Otherwise use the global limit.",
    withdrawal:"Any payment from zero up to the requested amount is allowed.",
    shipping:"At or above the threshold, free shipping is allowed. At or below it, charging a fee is allowed.",
    scores:"If A scores higher, return 1. If B scores higher, return 2. These are the only allowed outcomes.",
    expiry:"Accept the pass up to and including its expiration time. Reject it afterward."
  };
  const drafts = new Map(), beforeRepair = new Map();
  let current, result, snapshot, busy=false;
  const tabs = cases.map(c=>{
    const tab=document.createElement("button");
    tab.innerHTML=icon(c.icon)+c.title;
    tab.onclick=()=>{ if(!busy) {if(location.protocol==="file:") location.hash=c.slug;
      else history.replaceState(null,"","#"+c.slug);
      openCase(c);} };
    $("examples").append(tab);
    return tab;
  });
  const num=n=>n.toLocaleString("en-US");
  const pairs=n=>num(n)+(n===1?" pair":" pairs");
  function compact(values) {
    if (!values.length) return "None";
    const chunks=[];
    for(let i=0;i<values.length;i++) {
      const a=values[i];
      while(values[i+1]===values[i]+1)i++;
      const b=values[i];
      chunks.push(a===b ? a : b===a+1 ? a+", "+b : a+"–"+b);
    }
    return chunks.join(", ");
  }
  function setRun(text,kind="scan") {
    $("run").innerHTML=icon(kind)+"<span>"+text+"</span>";
    $("run").disabled=false;
  }
  function openCase(c,reset=false) {
    current=c;
    tabs.forEach((t,i)=>t.setAttribute("aria-pressed",String(c===cases[i])));
    if(reset){drafts.delete(c.slug);beforeRepair.delete(c.slug);}
    const values=drafts.get(c.slug)||c;
    $("title").textContent=c.title;
    $("brief").textContent=c.brief;
    $("draft").value=values.draft;
    $("expected").value=values.expected;
    $("reference").open=!c.samples||values.expected!==c.expected;
    $("vars").innerHTML=c.samples?["x","y","result"].map((v,i)=>'<span><b>'+v+'</b> '+c.names[i].toLowerCase()+'</span>').join(""):"";
    $("vars").hidden=!c.samples;
    $("share").hidden=!c.samples;
    $("share").querySelector("span").textContent="Share challenge";
    clear();
  }
  function original() {return $("draft").value===current.draft && $("expected").value===current.expected;}
  function clear() {
    result=null;
    $("undo").hidden=!beforeRepair.has(current.slug);
    $("error").hidden=true;
    $("guess").hidden=!current.samples||!original();
    $("run").disabled=false;
    $("output").classList.remove("result");
    const c=current;
    const active=c.samples && original();
    $("sheetNumber").textContent=active?"Challenge 0"+(cases.indexOf(c)+1)+" / 05":"Rule comparison";
    if(active && c.slug==="retry") {
      $("introText").innerHTML='Three sample tests pass. Can you find the <strong>one pair</strong> out of 65,536 that breaks the retry rule?';
    } else {
      $("introText").textContent=active?invitations[c.slug]:"Compare every pair of inputs from 0 to 255. Find where two rules disagree and inspect the results each one allows.";
    }
    if(!active) {
      $("output").innerHTML='<div class="line"><h3>Ready to compare</h3></div><p>Check whether both rules allow exactly the same outputs for every input pair.</p><p>Try <strong>(3, 5)</strong> with the default custom rule. Does a result of 6 belong in the answer set?</p>';
      if(c.samples||!original()) $("output").lastElementChild.textContent="Changes stay in this tab. The check reads the edited rules only.";
      setRun("Compare rules");
      return;
    }
    const parse=ProbeEngine.parse;
    const accepts=parse(c.draft), target=parse(c.expected);
    const samples=c.samples.map(([x,y,z])=>({x,y,z,pass:!!(accepts(x,y)&target(x,y)&(1n<<BigInt(z)))}));
    const passed=samples.filter(s=>s.pass).length;
    $("output").innerHTML='<div class="line"><h3>Sample tests</h3><span class="pill">'+passed+' / '+samples.length+' passed</span></div>'+
      '<table><thead><tr>'+c.names.map(n=>'<th scope="col">'+n+'</th>').join("")+'<th><span class="sr">Test status</span></th></tr></thead><tbody>'+
      samples.map(s=>'<tr><td>'+s.x+'</td><td>'+s.y+'</td><td>'+s.z+'</td><td><span class="sr">'+(s.pass?"Pass":"Fail")+'</span>'+icon(s.pass?"check":"fail")+'</td></tr>').join("")+'</tbody></table>';
    setRun("Check all 65,536 pairs");
  }
  function edit() {
    beforeRepair.delete(current.slug);
    drafts.set(current.slug,{draft:$("draft").value,expected:$("expected").value});
    clear();
  }
  ["draft","expected"].forEach(id=>{
    $(id).addEventListener("input",edit);
    $(id).addEventListener("keydown",e=>{
      if((e.metaKey||e.ctrlKey)&&e.key==="Enter"){e.preventDefault();result=null;run(null,e.isTrusted);}
    });
  });
  $("undo").onclick=()=>{
    if(busy)return;
    $("draft").value=beforeRepair.get(current.slug);
    edit();
    run();
  };
  $("reset").onclick=()=>{if(!busy) openCase(current,true);};
  $("syntax").onclick=()=>$("guide").showModal();
  document.querySelectorAll(".close").forEach(button=>button.onclick=()=>button.closest("dialog").close());
  $("share").onclick=()=>{
    if(!current.samples)return;
    const hosted="https://spec-probe.ofdlubgxtombtzzr.chatgpt.site/";
    $("permalink").value=hosted+"#"+current.slug;
    $("invite").textContent=invitations[current.slug];
    $("manualCopy").hidden=true;
    $("shareStatus").textContent="Your edits, guesses and results stay out of the link.";
    $("sharing").showModal();
  };
  async function copyChallenge(linkOnly) {
    const link=$("permalink").value;
    const text=linkOnly?link:$("invite").textContent+" "+link;
    $("manualCopy").hidden=true;
    try {
      await navigator.clipboard.writeText(text);
      $("shareStatus").textContent=linkOnly?"Link copied.":"Challenge and link copied.";
    } catch {
      if(!linkOnly) {
        $("manualCopy").value=text;
        $("manualCopy").hidden=false;
      }
      const field=$(linkOnly?"permalink":"manualCopy");
      field.focus();
      field.select();
      $("shareStatus").textContent="Use your device’s copy command to copy the selected text.";
    }
  }
  $("copyInvite").onclick=()=>copyChallenge(false);
  $("copyLink").onclick=()=>copyChallenge(true);
  $("guess").onclick=()=>{
    if(busy||!current.samples||!original())return;
    $("predictForm").reset();
    $("gxName").textContent=current.names[0]+" (x)";
    $("gyName").textContent=current.names[1]+" (y)";
    $("predictionBrief").textContent=current.brief;
    $("predictionDraft").textContent=summaries[current.slug];
    $("predictionCode").textContent=current.draft;
    $("prediction").showModal();
    $("gx").focus();
  };
  $("predictForm").onsubmit=e=>{
    e.preventDefault();
    const guess=[$("gx").valueAsNumber,$("gy").valueAsNumber];
    if(!guess.every(x=>Number.isInteger(x)&&x>=0&&x<256))return;
    $("prediction").close();
    run(guess,e.isTrusted);
  };
  function at(x,y) {
    const read=key=>ProbeEngine.values(ProbeEngine.parse(snapshot[key])(x,y));
    return {x,y,actual:read("draft"),expected:read("expected")};
  }
  function render(guess) {
    const c=current, r=result, diff=!!r.changed;
    $("guess").hidden=true;
    $("output").classList.add("result");
    const hit=guess&&Boolean(r.grid[guess[0]*256+guess[1]]);
    const point=hit?at(...guess):original()&&c.example?at(...c.example):r.first;
    selectedFirst=point?[point.x,point.y]:null;
    let title=diff?"Counterexample found":"Rules agree";
    if(!diff&&r.impossible)title="Same gaps in both rules";
    let html='<div class="line"><h3 class="'+(diff||r.impossible?"warn":"good")+'">'+icon(diff||r.impossible?"alert":"check")+title+'</h3><button class="quiet" id="explore">Explore</button></div>';
    if(diff) {
      if(guess) html+='<p class="verdict">'+(hit?"Correct. The rules differ at ":"The rules agree at ")+"("+guess.join(", ")+").</p>";
      const canExplain=original()&&c.example&&point.x===c.example[0]&&point.y===c.example[1];
      const explain=canExplain?c.explanation:hit?"Your pair exposes a difference in the allowed results.":"The rules disagree at x = "+point.x+" and y = "+point.y+".";
      html+='<p>'+explain+'</p><div class="pairs"><div>Proposed allows<strong>'+compact(point.actual)+'</strong></div><div>Intended allows<strong>'+compact(point.expected)+'</strong></div></div>';
      html+='<p class="summary">'+num(r.changed)+' of 65,536 input pairs '+(r.changed===1?"differs":"differ")+'.</p>';
    }else{
      html+='<p>Both rules permit the same results on all 65,536 pairs.</p><p>'+pairs(r.ambiguous)+(r.ambiguous===1?' allows':' allow')+' more than one answer. '+pairs(r.impossible)+(r.impossible===1?' allows':' allow')+' no answer.</p>';
    }
    $("output").innerHTML=html;
    if (!diff) $("explore").hidden=true;
    $("explore").onclick=explore;
    setRun(diff?"Try the intended rule":"Explore inputs",diff?"edit":"grid");
  }
  function run(guess=null,manual=false) {
    if(busy)return;
    if(result&&result.changed===0){explore();return;}
    if(result&&result.changed) {
      beforeRepair.set(current.slug,$("draft").value);
      $("draft").value=$("expected").value;
      drafts.set(current.slug,{draft:$("draft").value,expected:$("expected").value});
      clear();
    }
    let field="draft";
    try {
      ProbeEngine.parse($("draft").value);
      field="expected";
      ProbeEngine.parse($("expected").value);
    } catch(e) {
      if(field==="expected")$("reference").open=true;
      $("error").textContent=(field==="draft"?"Proposed":"Intended")+" rule. "+e.message;
      $("error").hidden=false;
      $(field).focus();
      return;
    }
    busy=true;
    $("run").disabled=true;
    $("run").textContent="Checking 65,536 input pairs…";
    requestAnimationFrame(()=>requestAnimationFrame(()=>{
      try {
        snapshot={draft:$("draft").value,expected:$("expected").value};
        result=ProbeEngine.check(snapshot.draft,snapshot.expected);
        render(guess);
        if(manual) globalThis.SpecTrial?.completed();
      }catch(e){
        clear();
        $("error").textContent=e.message;
        $("error").hidden=false;
      }finally{busy=false;}
    }));
  }
  $("run").onclick=e=>run(null,e.isTrusted);
  const colors=["#edece2","#35736b","#bd4728","#493553"];
  document.querySelectorAll(".legend span").forEach((el,i)=>el.style.setProperty("--c",colors[i]));
  const grid=$("grid"),ctx=grid.getContext("2d");
  let map;
  let selectedFirst;
  function inspect() {
    const x=$("x").valueAsNumber, y=$("y").valueAsNumber;
    ctx.putImageData(map,0,0);
    if (![x,y].every(v=>Number.isInteger(v)&&v>=0&&v<=255)){
      $("answer").textContent="Use whole inputs from 0 to 255.";
      return;
    }
    const pair=at(x,y);
    $("answer").innerHTML="<b>Proposed allows</b>"+compact(pair.actual)+"<b>Intended allows</b>"+compact(pair.expected);
    ctx.strokeStyle="#fff";ctx.lineWidth=3;ctx.strokeRect(x-4.5,y-4.5,10,10);
    ctx.strokeStyle="#17243c";ctx.lineWidth=1;ctx.strokeRect(x-4.5,y-4.5,10,10);
  }
  function select(x,y) { $("x").value=x; $("y").value=y; inspect(); }
  function explore() {
    const r=result;
    $("stats").textContent=pairs(r.changed)+(r.changed===1?" differs. ":" differ. ")+"The proposed rule adds results at "+pairs(r.added)+" and removes results at "+pairs(r.removed)+". Both axes start at 0 in the top left. x increases across and y down.";
    map=ctx.createImageData(256,256);
    const palette=colors.map(s=>[...s.slice(1).match(/../g).map(c=>parseInt(c,16)),255]);
    for(let i=0;i<65536;i++) map.data.set(palette[r.grid[i]],((i%256)*256+(i>>8))*4);
    $("next").hidden=!r.changed;
    $("next").disabled=r.changed<=1;
    $("repair").hidden=!r.changed;
    select(...(selectedFirst||[0,0]));
    $("details").showModal();
  }
  grid.onclick=e=>{
    const rect=grid.getBoundingClientRect();
    const v=n=>Math.max(0,Math.min(255,Math.floor(n*256)));
    select(v((e.clientX-rect.left)/rect.width),v((e.clientY-rect.top)/rect.height));
  };
  $("x").oninput=$("y").oninput=inspect;
  $("next").onclick=()=>{
    let i=Number($("x").value)*256+Number($("y").value);
    if(!Number.isInteger(i)||i<0||i>65535)i=-1;
    if(!result?.changed)return;
    do {i=(i+1)%65536;} while(!result.grid[i]);
    select(i>>8,i%256);
  };
  $("repair").onclick=()=>{$("details").close();run();};
  $("save").onclick=()=>{
    const {grid:unused,...totals}=result;
    const data={scope:"Two unsigned input bytes and one output byte",...snapshot,...totals};
    const href=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)+"\n"],{type:"application/json"}));
    const a=document.createElement("a");
    a.download="spec-probe-"+current.slug+".json";a.href=href;a.click();
    setTimeout(()=>URL.revokeObjectURL(href),30000);
  };
  const fromHash=()=>cases.find(c=>c.slug===location.hash.slice(1));
  openCase(fromHash()||cases[0]);
  addEventListener("hashchange",()=>{if(fromHash()){
      document.querySelectorAll("dialog[open]").forEach(d=>d.close());
      openCase(fromHash());
    }});
})();
