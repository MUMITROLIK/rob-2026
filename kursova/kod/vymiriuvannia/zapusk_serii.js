// Запуск серії прогонів у Gears (https://gears.aposteriori.com.sg).
// Вставляється в консоль браузера (або виконується javascript-інструментом)
// на сторінці Gears. Усе рахується на боці сторінки; програма робота про
// стартову позу й про цей скрипт нічого не знає.
//
// Що робить:
//  1) будує карту kursova/scena/custom_world.json і робота з камерою;
//  2) для кожної з 10 поз (starty.json) завантажує карту зі стартом,
//     запускає програму з window.__code і чекає завершення;
//  3) під час прогону кожні 20 мс рахує мінімальний зазор між габаритом
//     робота (квадрат 16 x 16 см) і коробками чи стіною: це перевірка
//     "не торкнувся" (зазор > 0 = торкання не було);
//  4) зберігає в window.__results: номер, час, консоль програми, зазор.
//
// Використання:
//   window.__code = '...текст misiya.py...';
//   window.__results = []; window.__series = {running: true, cur: 0};
//   window.__runAll3(window.__code, [1,2,3,4,5,6,7,8,9,10]);
//   // далі опитувати window.__results і window.__series.running

const BOXES = [[-100, 60], [90, 110], [-60, -110], [50, 40], [75, -80], [145, -80]];
const HALF = 8; // половина габариту робота, см (14 x 16 + колеса, з запасом)

// ---- карта і робот ---------------------------------------------------
const base = {type: "box", rotationMode: "degrees", rotation: [0, 0, 0],
  animationMode: "none", animationKeys: [], modelURL: "", modelScale: 10,
  modelAnimation: "None", imageType: "repeat", imageURL: "", uScale: 1,
  vScale: 1, physicsOptions: "fixed", magnetic: false, laserDetection: null,
  ultrasonicDetection: null, receiveShadows: false, castShadows: false,
  isPickable: true};
const obj = (pos, size, color) => Object.assign({}, base, {position: pos, size: size, color: color});
const objects = [obj([115, -150, 0.1], [60, 60, 0.2], "#ffb0b0ff")];          // зона успіху
for (const p of BOXES) objects.push(obj([p[0], p[1], 15], [30, 30, 30], "#808080ff"));
for (const [p, c] of [[[115, -150], "#e02020ff"], [[165, -150], "#2060e0ff"],
                      [[-150, -150], "#2060e0ff"], [[-20, 170], "#20b020ff"],
                      [[-150, 140], "#20b020ff"]]) {
  objects.push(obj([p[0], p[1], 5], [10, 10, 10], c));                          // маяки
}
window.__world = {worldName: "custom", options: {imageURL: "textures/maps/grid.png",
  groundType: "box", length: 100, width: 100, uScale: 1, vScale: 1, imageScale: 48,
  timer: "none", timerDuration: 60, timerEnd: "continue", wall: true, wallHeight: 7.7,
  wallThickness: 4.5, wallColor: "#1A1A1A", groundFriction: 1, wallFriction: 0.1,
  groundRestitution: 0, wallRestitution: 0.1, restartAnimationOnRun: false,
  objects: objects, startPos: "center", startPosXYZStr: "", startRotStr: "",
  startPosXYZ: null, startRot: null, arenaStartPosXYZ: null, arenaStartRot: null}};
const robot = JSON.parse(JSON.stringify(robotTemplates[0]));
robot.name = "default + camera (INPUT_6)";
if (!robot.components.find(c => c.type === 'CameraSensor')) {
  robot.components.push({type: "CameraSensor", position: [0, 5, 8], rotation: [0, 0, 0], options: {}});
}
main.loadRobot(JSON.stringify(robot));
window.__starts = [[-124, -4, 98], [-144, -85, 111], [-103, 147, 182], [-46, 94, 283],
  [19, -15, 140], [149, 42, 146], [5, -104, 148], [129, 160, 316], [30, 126, 45], [-48, 17, 259]];
window.__setPose = function (n) {
  const s = window.__starts[n - 1];
  const w = JSON.parse(JSON.stringify(window.__world));
  w.options.startPosXYZStr = s[0] + "," + s[1];
  w.options.startRotStr = String(s[2]);
  simPanel.loadWorld(JSON.stringify(w));
};

// ---- зазор габариту робота до коробок і стіни -----------------------
window.__clearanceNow = function () {
  const b = robots[0].body; b.computeWorldMatrix(true);
  const M = b.getWorldMatrix(); const inv = M.clone().invert();
  const T = (x, z) => BABYLON.Vector3.TransformCoordinates(new BABYLON.Vector3(x, 0, z), M);
  const L = (x, z) => BABYLON.Vector3.TransformCoordinates(new BABYLON.Vector3(x, 0, z), inv);
  const pts = []; const N = 8;
  for (let i = 0; i <= N; i++) { const u = -HALF + 2 * HALF * i / N; pts.push([u, -HALF], [u, HALF], [-HALF, u], [HALF, u]); }
  const world = pts.map(p => T(p[0], p[1]));
  let best = 999;
  for (const c of BOXES) {
    for (const w of world) {
      best = Math.min(best, Math.hypot(Math.max(Math.abs(w.x - c[0]) - 15, 0), Math.max(Math.abs(w.z - c[1]) - 15, 0)));
    }
    for (const [sx, sz] of [[-15, -15], [-15, 15], [15, -15], [15, 15]]) {
      const l = L(c[0] + sx, c[1] + sz);
      best = Math.min(best, Math.hypot(Math.max(Math.abs(l.x) - HALF, 0), Math.max(Math.abs(l.z) - HALF, 0)));
    }
  }
  let wall = 999;
  for (const w of world) wall = Math.min(wall, 200 - Math.max(Math.abs(w.x), Math.abs(w.z)));
  return {box: best, wall: wall, x: b.absolutePosition.x, z: b.absolutePosition.z};
};
window.__mon = {min: 999, t: 0, where: null, on: false, t0: 0};
if (window.__monTimer) clearInterval(window.__monTimer);
window.__monTimer = setInterval(() => {
  if (!window.__mon.on) return;
  const c = window.__clearanceNow(); const m = Math.min(c.box, c.wall);
  if (m < window.__mon.min) {
    window.__mon.min = m; window.__mon.t = (Date.now() - window.__mon.t0) / 1000;
    window.__mon.where = [Math.round(c.x), Math.round(c.z), c.box < c.wall ? 'box' : 'wall'];
  }
}, 20);

// ---- серія -----------------------------------------------------------
window.__runAll3 = async function (code, poses) {
  for (const n of poses) {
    window.__series.cur = n;
    filesManager.modified = true;            // інакше Gears візьме програму з блоків
    filesManager.files['main.py'] = code;
    window.__setPose(n);
    await new Promise(r => setTimeout(r, 2500));
    simPanel.clearConsole();
    window.__mon = {min: 999, t: 0, where: null, on: true, t0: Date.now()};
    const t0 = performance.now(); simPanel.runSim();
    await new Promise(r => setTimeout(r, 1500));
    while (skulpt.running) { await new Promise(r => setTimeout(r, 100)); }
    const tEnd = (performance.now() - t0) / 1000;
    window.__mon.on = false;
    await new Promise(r => setTimeout(r, 500));
    const c = window.__clearanceNow();
    window.__results.push({n: n, t: tEnd, con: simPanel.$consoleContent.text().trim(),
      mon: JSON.parse(JSON.stringify(window.__mon)), fin: [c.x, c.z]});
  }
  window.__series.running = false;
};
