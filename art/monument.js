// The entire sculpture shares one interleaved buffer and one draw call.
(async function mountMonument() {
  const stage = document.querySelector(".stage");
  const scene = stage.querySelector(".monument");
  const canvas = scene.querySelector("canvas");
  const motion = matchMedia("(prefers-reduced-motion: reduce)");
  const gl = canvas.getContext("webgl", {
    alpha: true, antialias: true, powerPreference: "low-power"
  });
  if (!gl) return;

  const vertexSource = `
    attribute vec3 position, normal, pigment;
    uniform vec4 camera;
    uniform float aspect;
    varying vec3 objectPoint, surfaceNormal, baseColor, viewPoint;
    void main() {
      vec3 p = position / 4096.;
      float cy = cos(camera.x), sy = sin(camera.x);
      float cp = cos(camera.y), sp = sin(camera.y);
      mat3 yaw = mat3(cy,0.,sy, 0.,1.,0., -sy,0.,cy);
      mat3 tilt = mat3(1.,0.,0., 0.,cp,sp, 0.,-sp,cp);
      mat3 rotation = tilt * yaw;
      vec3 v = rotation * (p - vec3(.34,camera.w,0.));
      float depth = camera.z - v.z;
      gl_Position = vec4(v.x * 2.85 / aspect, v.y * 2.85, depth * 1.01 - .5, depth);
      surfaceNormal = rotation * normal;
      viewPoint = vec3(-v.xy, depth);
      baseColor = pigment;
      objectPoint = p;
    }`;
  const fragmentSource = `
    precision highp float;
    varying vec3 objectPoint, surfaceNormal, baseColor, viewPoint;
    float hash(vec3 p) {
      p = fract(p * .3183099 + vec3(.11,.23,.47));
      p *= 17.;
      return fract(p.x*p.y*p.z*(p.x+p.y+p.z));
    }
    float grain(vec3 p) {
      vec3 i=floor(p), f=fract(p);
      f=f*f*(3.-2.*f);
      return mix(mix(mix(hash(i),hash(i+vec3(1,0,0)),f.x),
                     mix(hash(i+vec3(0,1,0)),hash(i+vec3(1,1,0)),f.x),f.y),
                 mix(mix(hash(i+vec3(0,0,1)),hash(i+vec3(1,0,1)),f.x),
                     mix(hash(i+vec3(0,1,1)),hash(i+1.),f.x),f.y),f.z);
    }
    void main() {
      vec3 n=normalize(surfaceNormal), v=normalize(viewPoint);
      if(dot(n,v)<0.) n=-n;
      vec3 light=normalize(vec3(-.72,.88,.57));
      float sun=max(dot(n,light),0.);
      float weather=grain(objectPoint*4.3)*.65+grain(objectPoint*16.)*.35;
      float fleck=grain(objectPoint*108.);
      vec3 tint=mix(baseColor*vec3(.69,.78,.74),baseColor*vec3(1.16,1.10,.99),weather);
      vec3 color=tint*(.39 + 1.14*sun)*(.83 + fleck*.25);
      color+=vec3(.35,.31,.20)*pow(max(dot(n,normalize(light+v)),0.),22.)*(.4+weather);
      color+=vec3(.13,.17,.13)*pow(1.-max(dot(n,v),0.),3.);
      gl_FragColor=vec4(color,1.);
    }`;

  let program, buffer, cameraUniform, aspectUniform;
  let visible = true, lost = false, frame = 0, last = 0, elapsed = 0;
  let pointer = 0, orbit = 0, dragStart = null, dragOrigin = 0, dragYaw = 0, progress = 0;
  const response = await fetch("art/monument.bin");
  if (!response.ok) return;
  const mesh = await response.arrayBuffer();
  if (!mesh.byteLength || mesh.byteLength % 36) return;

  function compile(type, source) {
    const shader = gl.createShader(type);
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(shader));
    return shader;
  }
  function prepare() {
    program = gl.createProgram();
    for (const [type, source] of [[gl.VERTEX_SHADER, vertexSource], [gl.FRAGMENT_SHADER, fragmentSource]]) {
      const shader = compile(type, source);
      gl.attachShader(program, shader);
      gl.deleteShader(shader);
    }
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(program));
    gl.useProgram(program);
    buffer = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
    gl.bufferData(gl.ARRAY_BUFFER, mesh, gl.STATIC_DRAW);
    for (const [name, type, unit, offset] of [
      ["position", gl.SHORT, false, 0], ["normal", gl.BYTE, true, 6], ["pigment", gl.UNSIGNED_BYTE, true, 9]
    ]) {
      const location = gl.getAttribLocation(program, name);
      gl.enableVertexAttribArray(location);
      gl.vertexAttribPointer(location,3,type,unit,12,offset);
    }
    cameraUniform = gl.getUniformLocation(program, "camera");
    aspectUniform = gl.getUniformLocation(program, "aspect");
    gl.enable(gl.DEPTH_TEST);
    gl.clearColor(0,0,0,0);
    resize();
  }
  function resize() {
    const scale = Math.min(devicePixelRatio, 1.5, 1550 / Math.max(canvas.clientWidth,canvas.clientHeight,1));
    canvas.width = Math.max(1, Math.round(canvas.clientWidth*scale));
    canvas.height = Math.max(1, Math.round(canvas.clientHeight*scale));
    gl.viewport(0,0,canvas.width,canvas.height);
    schedule();
  }
  function schedule() {
    if (!frame && !lost && visible && !document.hidden) frame = requestAnimationFrame(draw);
  }
  function draw(now) {
    frame = 0;
    if (!motion.matches && last && now-last < 31) { schedule(); return; }
    const dt = last ? Math.min((now-last)/1000,.08) : 0;
    last = now;
    if (!motion.matches) elapsed += dt;
    orbit += ((motion.matches ? 0 : pointer) + dragYaw - orbit) * (motion.matches ? 1 : 1-Math.exp(-dt*7));
    const still = motion.matches;
    const arrival = still ? 0 : Math.exp(-elapsed*.88);
    const scroll = still ? 0 : progress;
    const aspect = canvas.width / canvas.height;
    const yaw = -.38 + orbit + arrival*.75 + scroll*1.6 + (still ? 0 : Math.sin(elapsed*.24)*.13);
    const pitch = -.09 - scroll*.10 + arrival*.08;
    const distance = Math.max(7.85, 6.35/aspect) - scroll*.44 + arrival*.88;
    gl.uniform4f(cameraUniform,yaw,pitch,distance,1.55+scroll*.24);
    gl.uniform1f(aspectUniform,aspect);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.drawArrays(gl.TRIANGLES,0,mesh.byteLength/12);
    if (!scene.classList.contains("ready")) {
      scene.classList.add("ready");
      canvas.tabIndex = 0;
    }
    if (!still) schedule();
  }
  function trackScroll() {
    const rect = stage.parentElement.getBoundingClientRect();
    progress = Math.min(1, Math.max(0,-rect.top / Math.max(1,rect.height-stage.clientHeight*.55)));
    schedule();
  }
  prepare();
  new ResizeObserver(resize).observe(scene);
  new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    if (visible) { last=0; schedule(); }
    else { cancelAnimationFrame(frame); frame=0; }
  }).observe(scene);
  addEventListener("scroll",trackScroll,{passive:true});
  document.addEventListener("visibilitychange",()=>{last=0;schedule();});
  stage.addEventListener("pointermove", e => {
    if (e.pointerType === "mouse") pointer = (e.clientX/innerWidth-.5)*.28;
  },{passive:true});
  stage.addEventListener("pointerleave",()=>{pointer=0;});
  canvas.addEventListener("keydown", e=>{
    if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
    e.preventDefault();
    dragYaw += e.key === "ArrowRight" ? .2 : -.2;
    schedule();
  });
  canvas.addEventListener("pointerdown",e=>{
    dragStart=e.clientX; dragOrigin=dragYaw; canvas.setPointerCapture(e.pointerId);
  });
  canvas.addEventListener("pointermove",e=>{
    if (dragStart===null) return;
    dragYaw=dragOrigin+(e.clientX-dragStart)*4.6/canvas.clientWidth;
    schedule();
  });
  canvas.addEventListener("lostpointercapture",()=>{dragStart=null;});
  canvas.addEventListener("webglcontextlost",e=>{
    e.preventDefault();lost=true;cancelAnimationFrame(frame);frame=0;scene.classList.remove("ready");
  });
  canvas.addEventListener("webglcontextrestored",()=>{lost=false;prepare();});
  motion.addEventListener("change",schedule);
  trackScroll();
})().catch(error => console.warn("Monument:",error.message));
