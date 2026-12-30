"use strict";
const $ = id => document.getElementById(id);
const data = JSON.parse($("data").textContent);
const names = {borderline:"Borderline LBW", nick:"Bat edge", doubt:"Doubtful transient",
  crease:"Run out", blocked:"Occlusion", high:"Bail height", import:"Imported capture"};
let entry, result, frame, frozen, timer;
const selected = new Map();
const ms = t => (Math.abs(t)<.00005 ? "0.0" : (1000*t).toFixed(1))+" ms";
const impactTime = () => result.tracking.views.reduce((sum,v)=>sum+v.impact,0)/2;
const mm = x => (x*1000).toFixed(1)+" mm";
function button(title, run) {
  const node = document.createElement("button");
  node.textContent = title;
  node.onclick = run;
  return node;
}
function row(parent, label, value) {
  const line = document.createElement("div");
  line.className = "row";
  const v = document.createElement("span");
  v.textContent = value;
  v.className = "value";
  line.append(label, v);
  $(parent).append(line);
}
function nearest(times, t) {
  return times.reduce((best, x, i) => Math.abs(x-t)<Math.abs(times[best]-t) ? i : best, 0);
}
function drawFrame(index, t) {
  const view = result.tracking.views[index];
  const camera = entry.cameras[index];
  const pair = result.tracking.rows.find(row => row.indices[0]===frame);
  const i = pair ? pair.indices[index] : nearest(view.times, t);
  const canvas = $("view"+index);
  const ctx = canvas.getContext("2d");
  const cite = $("cite"+index);
  const available = index===0 || !!pair;
  cite.textContent = available ? view.id+" · "+view.frames[i] : "Missing frame";
  cite.disabled = !available;
  canvas.dataset.frame = available ? view.frames[i] : "";
  ctx.fillStyle = "#0e181a";
  ctx.fillRect(0,0,640,360);
  if (!available) {
    ctx.fillStyle = "#ffca78";
    ctx.font = "18px system-ui";
    ctx.fillText("No paired frame",240,180);
    return;
  }
  const image = new Image();
  image.onload = () => {
    if (canvas.dataset.frame !== String(view.frames[i]) || result.tracking.views[index] !== view) return;
    ctx.drawImage(image,0,0,640,360);
    const [w,h] = camera.size;
    for (let j=Math.max(0,i-6);j<=i;j++) {
      const point = view.hits[j][0];
      if (!point) continue;
      ctx.beginPath();
      ctx.arc(point[0]*640/w, point[1]*360/h, j===i?10:3,0,Math.PI*2);
      ctx.strokeStyle = "#f8ffdb";
      ctx.lineWidth = 1.7;
      ctx.stroke();
    }
    if (!view.hits[i][0]) {
      ctx.fillStyle = "#17262a";
      ctx.fillRect(15,15,145,32);
      ctx.fillStyle = "#ffca78";
      ctx.font = "15px system-ui";
      ctx.fillText("Ball obscured",27,36);
    }
  };
  image.src = "data:image/jpeg;base64,"+entry.frames[index][i];
  cite.onclick = () => jump(view.times[i]);
  canvas.onclick = () => {
    if (canvas.style.objectFit) {
      canvas.style.objectFit = "";
      canvas.style.objectPosition = "";
    } else {
      const p = view.hits[i][0];
      canvas.style.objectFit = "none";
      canvas.style.objectPosition = p ? (p[0]*100/camera.size[0])+"% "+(p[1]*100/camera.size[1])+"%" : "center";
    }
  };
}
function waveform(t) {
  const canvas = $("wave"), ctx = canvas.getContext("2d");
  const x = time => (time-impactTime()+.075)*7000;
  ctx.fillStyle = "#152225";
  ctx.fillRect(0,0,1050,120);
  for (let i=0;i<2;i++) {
    const audio = entry.audio[i];
    const y = i*56+33;
    ctx.fillStyle = "#9db1b1";
    ctx.font = "13px system-ui";
    ctx.fillText(audio ? audio.name : "Missing microphone",14,y-10);
    if (!audio) continue;
    ctx.fillStyle = "#80cbb1";
    audio.peaks.forEach((p,j) => {
      const h = p/800;
      ctx.fillRect(x(audio.start+audio.length*j/600),y-h,2,h*2);
    });
    const event = result.sound.events[i];
    if (event.time !== null) {
      ctx.fillStyle = "#ffca78";
      ctx.fillRect(x(event.time),y-23,2,46);
    }
  }
  ctx.fillStyle = "#b9e980";
  ctx.fillRect(x(t),0,2,120);
  ctx.fillStyle = "#f3f3f3";
  ctx.fillRect(x(impactTime()),0,1,120);
}
function stop() {
  clearInterval(timer);
  timer = null;
  $("play").textContent = "Play";
}
function show(index) {
  const view = result.tracking.views[0];
  frame = Math.max(0,Math.min(index,view.times.length-1));
  const t = view.times[frame];
  $("scrub").value = frame;
  $("time").textContent = ms(t-impactTime());
  drawFrame(0,t);
  drawFrame(1,t);
  waveform(t);
}
function jump(time) {
  stop();
  show(nearest(result.tracking.views[0].times,time));
}
function chart() {
  const canvas = $("wicket"), ctx = canvas.getContext("2d");
  const projection = result.forecast;
  canvas.hidden = !projection || result.case.kind !== "lbw";
  if (canvas.hidden) return;
  const {half_width_m:half,top_m:top,radius_m:r,target:[x,,z],sigma_m:sigma} = projection;
  const X = a => 150+a*235, Z = a => 192-a*235;
  ctx.clearRect(0,0,300,212);
  ctx.fillStyle = "#2a3d36";
  ctx.fillRect(X(-half),Z(top),half*470,top*235);
  ctx.strokeStyle = "#9fc7a6";
  ctx.setLineDash([4,3]);
  ctx.strokeRect(X(-half),Z(top),half*470,top*235);
  ctx.setLineDash([]);
  ctx.fillStyle = "#e5c99c";
  const [width,stump,bail] = result.case.wicket;
  for (const a of [-width*.7,0,width*.7]) ctx.fillRect(X(a)-3,Z(stump),6,stump*235);
  if (bail>0) ctx.fillRect(X(-width*.96),Z(stump+bail),width*1.92*235,3);
  ctx.fillStyle = "#9db1b1";
  ctx.font = "12px system-ui";
  ctx.fillText("Leg",23,192);
  ctx.fillText("Off",253,192);
  ctx.fillText("Wicket plane",12,20);
  ctx.beginPath();
  ctx.arc(X(x),Z(z),(r+2*sigma)*235,0,Math.PI*2);
  ctx.fillStyle = "#ffca7844";
  ctx.fill();
  ctx.beginPath();
  ctx.arc(X(x),Z(z),r*235,0,Math.PI*2);
  ctx.fillStyle = "#dc5541";
  ctx.fill();
  ctx.strokeStyle = "#ffe8bb";
  ctx.stroke();
}
function describe() {
  const c = result.case, profile = data.profiles[c.profile];
  const flight = result.tracking.flight;
  $("kind").textContent = c.kind.toUpperCase();
  $("origin").textContent = c.origin;
  const title = document.createElement("h2");
  title.textContent = result.decision === "review" ? "Undetermined" : result.decision[0].toUpperCase()+result.decision.slice(1);
  const reason = document.createElement("small");
  reason.textContent = result.reason;
  $("summary").replaceChildren(title,reason);
  for (const id of ["measurements","metrics","links"]) $(id).replaceChildren();
  row("measurements","On field",c.original);
  row("measurements","Edition",profile.name.includes(profile.edition) ? profile.name : profile.name+" · "+profile.edition);
  if (result.rules.wicket) {
    const check = browserRule(c,flight,profile);
    if (check.wicket!==result.rules.wicket || (result.decision!=="review" && check.outcome!==result.decision))
      throw Error("Rule mismatch");
    row("measurements","Pitch",result.rules.landing);
    row("measurements","Impact",result.rules.impact);
    row("measurements","Wicket",result.rules.wicket);
    row("measurements","Model hit chance",(result.forecast.hit_probability*100).toFixed(1)+"%");
    row("measurements","Target x / z",mm(flight.target[0])+" / "+mm(flight.target[2]));
  }
  if (flight && flight.clearance!==null) row("measurements","Bat distance",mm(flight.clearance));
  row("measurements","Acoustic",result.sound.label);
  row("measurements","Geometry",flight?.contact || "unavailable");
  $("acoustic").textContent = result.sound.events.map(e => e.time===null?"quiet":ms(e.time-impactTime())).join(" / ");
  $("listen").disabled = entry.audio.length===0;
  const thermal = result.thermal;
  $("heat").hidden = thermal.status !== "measured";
  if (thermal.status === "measured") {
    const ctx = $("heat").getContext("2d");
    ctx.clearRect(0,0,330,110);
    thermal.residual_k.forEach((line,y)=>line.forEach((v,x)=>{
      const intensity = Math.min(255,Math.round(Math.abs(v)*90));
      ctx.fillStyle = v>0 ? "rgb("+intensity+",60,40)" : "rgb(30,55,"+intensity+")";
      ctx.fillRect(x*10,y*10,10,10);
    }));
    ctx.fillStyle = "#e8efeb";
    ctx.font = "12px system-ui";
    ctx.fillText("Residual relative to baseline",124,36);
    ctx.fillText("Peak "+thermal.offset_px.join(", ")+" px",124,60);
  }
  $("thermal").textContent = thermal.status==="measured" ?
    "Thermal · "+thermal.peak_k.toFixed(2)+" K residual, frame "+thermal.frame :
    "Thermal · Unavailable";
  result.tracking.views.forEach(v => {
    row("metrics",v.id,v.rms.toFixed(3)+" px RMS · "+ms(v.uncertainty)+" clock bound");
    if (v.grid) row("metrics","Check grid",v.grid.rms_px.toFixed(3)+" px RMS · "+v.grid.count+" points");
    if (v.marker_error_s!==null) row("metrics","Check pulse",(v.marker_error_s*1000).toFixed(3)+" ms");
    row("metrics","Dropped frames",v.missing.join(", ") || "None");
  });
  if (flight) row("metrics","Flight residual",mm(flight.model.rms));
  if (flight && flight.projectable) {
    row("metrics","Model uncertainty",mm(flight.uncertainty));
    row("metrics","Impact in line",(result.forecast.impact_in_line_probability*100).toFixed(1)+"%");
  }
  for (const [a,b] of result.tracking.occlusion_intervals_s)
    row("metrics","Stereo gap",ms(a-impactTime())+" to "+ms(b-impactTime()));
  if (result.sound.features) row("metrics","Delay mismatch",result.sound.features[4].toFixed(3)+" ms");
  for (const [label,e] of Object.entries(result.events)) row("metrics",label,e.xyz.map(mm).join(" / "));
  if (result.rules.wicket) {
    const alt = c.profile==="test-2026" ? "cup-2024" : "test-2026";
    const other = browserRule(c,flight,data.profiles[alt]);
    row("metrics","Other edition",data.profiles[alt].name+" · "+other.wicket+" · "+other.outcome);
  }
  row("metrics","Capture SHA-256",result.capture_sha256);
  $("links").append(button("First interception",()=>jump(result.tracking.views[0].impact)));
  for (const e of result.sound.events) if (e.time!==null)
    $("links").append(button(e.id+" · "+ms(e.time-impactTime()),()=>jump(e.time)));
  for (const [label,e] of Object.entries(result.events))
    $("links").append(button(label+" · "+ms(e.time-impactTime()),()=>jump(e.time)));
  chart();
}
function select(item) {
  stop();
  entry = item;
  result = entry.result;
  frozen = selected.get(entry.hash);
  Array.from($("cases").children).forEach((node,i)=>node.setAttribute("aria-pressed",data.cases[i].hash===item.hash));
  $("scrub").max = result.tracking.views[0].times.length-1;
  $("bounce").disabled = !result.tracking.flight;
  $("verdict").replaceChildren(...result.choices.map(v=>new Option(v,v)));
  $("verdict").value = frozen?.choice || result.choices.at(1) || "defer";
  $("name").value = frozen?.reviewer || "";
  $("reason").value = frozen?.reason || "";
  for (const id of ["name","reason","verdict","freeze"]) $(id).disabled = !!frozen;
  $("export").disabled = !frozen;
  $("status").textContent = frozen ? "Evidence frozen · "+frozen.choice : "";
  $("reason").placeholder = "Explain your decision";
  if (result.choices.length===3) $("reason").placeholder = "Explain any decision to retain the original call";
  describe();
  jump(result.tracking.views[0].impact);
  if (frozen) jump(result.tracking.views[0].times[result.tracking.views[0].frames.indexOf(frozen.citations[0].frame)]);
}
$("freeze").onclick = () => {
  const reviewer = $("name").value.trim(), reason = $("reason").value.trim();
  const choice = $("verdict").value;
  const citations = result.tracking.views.map((view,i)=>({id:view.id,frame:Number($("view"+i).dataset.frame)}));
  if (!result.choices.includes(choice) || !reviewer || !reason || citations.some((c,i)=>!$("view"+i).dataset.frame)) {
    $("status").textContent = "Enter a reviewer, reason and paired frame.";
    return;
  }
  frozen = {version:2, case:result.case.id,evidence_sha256:entry.hash,reviewer,choice,reason,citations,
    findings:{profile:result.case.profile, original:result.case.original, recommendation:result.decision,
      reason:result.reason, boundaries:result.rules, acoustic:result.sound.label, thermal:result.thermal.status,
      hit_probability:result.forecast?.hit_probability ?? null, capture_sha256:result.capture_sha256},
    state:choice==="defer"?"deferred":"decided"};
  selected.set(entry.hash,frozen);
  select(entry);
};
$("export").onclick = () => {
  const link = document.createElement("a");
  link.download = frozen.case+".receipt.json";
  link.href = URL.createObjectURL(new Blob([JSON.stringify(frozen,null,2)],{type:"application/json"}));
  link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),2000);
};
let player;
$("listen").onclick=async()=>{
  player ??= new AudioContext();
  await player.resume();
  const start = player.currentTime + .01;
  const first = Math.min(...entry.audio.map(a=>a.start));
  for (const audio of entry.audio) {
    const bytes = Uint8Array.from(atob(audio.pcm), ch=>ch.charCodeAt(0));
    const pcm = new Int16Array(bytes.buffer);
    const buffer = player.createBuffer(1,pcm.length,audio.hz);
    buffer.getChannelData(0).set(Float32Array.from(pcm,x=>x/32768));
    const source = player.createBufferSource();
    source.buffer = buffer;
    const gain = player.createGain();
    gain.gain.value = 1/entry.audio.length;
    source.connect(gain).connect(player.destination);
    source.start(start + audio.start-first);
  }
};
$("prev").onclick=()=>{stop();show(frame-1)};
$("next").onclick=()=>{stop();show(frame+1)};
$("scrub").oninput=()=>{stop();show(Number($("scrub").value))};
$("impact").onclick=()=>jump(result.tracking.views[0].impact);
$("bounce").onclick=()=>jump(result.tracking.flight.model.bounce);
$("wave").onclick=e=>jump(impactTime()+e.offsetX/$("wave").clientWidth*.15-.075);
$("play").onclick=()=>{
  if (timer) return stop();
  if (frame===Number($("scrub").max)) show(0);
  $("play").textContent="Pause";
  timer=setInterval(()=>frame===Number($("scrub").max)?stop():show(frame+1),95);
};
let currentClip;
function marker(n) {
  const point = currentClip?.points[n];
  $("marker").hidden = !point;
  $("point").textContent = point ? "2D ball estimate · "+point.center.map(Math.round).join(", ")+" px" : "No reliable ball point";
  if (point) {
    $("marker").style.left = point.center[0]/9.6+"%";
    $("marker").style.top = point.center[1]/5.4+"%";
  }
}
function seek(index) {
  const n = Math.max(0,Math.min(index,99));
  $("clip").pause();
  $("clip").currentTime=(n+.1)/25;
  $("seek").value=n;
  $("index").textContent="Frame "+n;
  marker(n);
}
function footage(clip) {
  currentClip = clip;
  $("clip").src=clip.video ? "data:video/webm;base64,"+clip.video : clip.media_url;
  $("notes").replaceChildren();
  for (const other of data.credits.clips) $("notes").append(button(other.title,()=>footage(other)));
  for (const [n,note] of clip.notes) $("notes").append(button(n+" · "+note,()=>seek(n)));
  const source = document.createElement("a");
  source.href=clip.url;
  source.textContent=clip.title+" by "+data.credits.author;
  const license = document.createElement("a");
  license.href=data.credits.license_url;
  license.textContent=data.credits.license;
  $("credit").replaceChildren(source," · ",license," · "+data.credits.location+" · "+data.credits.changes);
  $("clip").onloadedmetadata=()=>seek(clip.notes[0][0]);
}
$("clip").ontimeupdate=()=>{
  const index=Math.min(99,Math.floor($("clip").currentTime*25));
  $("seek").value=index;
  $("index").textContent="Frame "+index;
  marker(index);
};
$("back").onclick=()=>seek(Number($("seek").value)-1);
$("ahead").onclick=()=>seek(Number($("seek").value)+1);
$("seek").oninput=()=>seek(Number($("seek").value));
$("lab").onclick=()=>{
  $("desk").hidden=false;$("real").hidden=true;$("clip").pause();
  $("lab").setAttribute("aria-pressed","true");$("footage").setAttribute("aria-pressed","false");
};
$("footage").onclick=()=>{
  stop();$("desk").hidden=true;$("real").hidden=false;
  $("lab").setAttribute("aria-pressed","false");$("footage").setAttribute("aria-pressed","true");
  footage(data.credits.clips[0]);
};
// The offline export retains immediate, self-contained payloads. The public
// Pages build supplies a manifest and independent relative case resources.
const cachedCases = new Map();
let requested = 0;
async function choose(item) {
  const generation = ++requested;
  stop();
  const layout = $("desk").querySelector(".layout");
  const ready = item.result ? item : cachedCases.get(item.hash);
  if (ready) {
    select(ready);
    $("case-load").textContent = "Ready · "+names[item.name];
    layout.inert = false;
    return;
  }
  layout.inert = true;
  $("case-load").textContent = "Loading · "+names[item.name];
  try {
    const response = await fetch(item.href,{credentials:"omit"});
    if (!response.ok) throw Error("Case unavailable");
    const loaded = await response.json();
    if (loaded.hash!==item.hash || loaded.name!==item.name || !loaded.result)
      throw Error("Case receipt mismatch");
    cachedCases.set(item.hash,loaded);
    if (generation!==requested) return;
    select(loaded);
    $("case-load").textContent = "Ready · "+names[item.name];
    layout.inert = false;
  } catch (_) {
    if (generation!==requested) return;
    $("case-load").textContent = "Could not load "+names[item.name]+". Select it again to retry.";
    layout.inert = !entry;
  }
}
for (const item of data.cases) $("cases").append(button(names[item.name],()=>void choose(item)));
void choose(data.cases[0]);
