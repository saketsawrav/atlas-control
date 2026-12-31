// While a game starts, Steam shows a film of a controller. What the game's layout uses is blue, and it is pressed and moved in turn.
// These are the same films with the Atlas 8. Every movement was measured in Steam's films, which have 180 frames in 3 seconds.
const FRAMES = 180;
const BLUE = "#1a9fff";
const THIN = 5;
const THICK = 9;
const STICKS = { left: [375, 421], right: [1547, 546] } as const;
const CAP = 32;
const HANGS = 26; // Steam draws sticks a little from above, so the cap is below the middle
const NECK = -9;
const DPAD = [449, 555] as const;
const FACE = { north: [1617, 363], west: [1566, 416], east: [1669, 416], south: [1617, 468] } as const;
const SCREEN = [1000, 567] as const;
const TO_SCREEN = 1.2; // the way of the pointer, on the wider Atlas

type Track = readonly (readonly number[])[]; // a frame, then the values at that frame
const GLOW: Track = [[6, .03], [7, .15], [8, .35], [10, 1], [150, 1], [152, .97], [155, .84], [164, .22], [167, .06], [170, 0]];
const POP: Track = [[9, 1], [10, 1.29], [11, 1.29], [13, 1.19], [15, 1.13], [20, 1.03], [25, 1]];
const PRESSES = { north: [35, 133], east: [63, 73, 83], west: [103], south: [108] } as const; // the frames where they start
const DPAD_EDGES: Track = [[35, 0, 0, 0, 0], [40, 0, 0, 0, -3], [45, 0, 0, 0, 0], [76, 0, 0, 0, 0], [80, 4, -2, 0, 0], [83, 4, -4, 0, 0], [86, 4, -2, 0, 0], [90, 0, 0, 0, 0],
  [108, 0, 0, 0, 0], [109, -2, 0, 0, 0], [121, -2, 0, 0, 0], [122, 0, 0, 0, 0], [128, 0, 0, 0, 0], [129, -2, 0, 0, 0], [141, -2, 0, 0, 0], [142, 0, 0, 0, 0]]; // left, right, top, bottom
const AROUND: Track = [[30, 0, 0], [32, 0, -3], [36, 0, -21], [39, 0, -31], [60, 0, -31], [62, -2, -31], [68, -19.5, -32], [90, -20, -32], [91, -20, -33], [93, -12.5, -37], [94, -7.5, -39],
  [95, 0, -39.5], [97, 12, -37], [98, 16, -35], [100, 20, -31.5], [120, 20, -31.5], [124, 12, -21], [126, 6, -11], [128, 2, -3], [130, 0, 0]];
const sideways = (...track: number[][]): Track => track.map(([frame, x]) => [frame, x, 0]);
const SHORT = sideways([30, 0], [32, -2], [36, -14], [39, -20], [41, -20], [44, -14], [48, -2], [50, 0], [71, 0], [74, 6], [78, 18], [80, 20], [82, 18], [86, 6], [89, 0], [110, 0], [112, -2],
  [116, -14], [119, -20], [121, -20], [124, -14], [127, -4.5], [130, 0]);
const WITH_CLICKS = sideways([30, 0], [32, -2], [36, -14], [39, -20], [51, -20], [53, -12], [58, 15.5], [60, 20], [70, 20], [74, 10], [79, 0], [110, 0], [114, -10], [119, -20], [131, -20], [136, -6], [140, 0]);
const AND_BACK = sideways([30, 0], [33, -4.5], [36, -14], [39, -20], [51, -20], [53, -12], [56, 6], [58, 15.5], [60, 20], [80, 20], [82, 12], [87, -14], [89, -20], [111, -20], [116, -6], [120, 0]);
const TRIGGER: Track = [[81, 0], [83, 6], [85, 19], [88, 10], [92, 2], [97, 0], [101, 0], [103, 6], [105, 18], [106, 17], [108, 10], [111, 4], [115, 0]];
const SEEN: Track = [[11, 0], [14, .11], [16, .22], [18, .36], [22, .65], [24, .79], [26, .9], [29, 1], [150, 1], [153, .95], [156, .8], [159, .59], [162, .36], [165, .16], [168, .03], [170, 0]];
const POINT_CLICK: Track = [[31, -22], [33, -27], [35, -38], [37, -56], [42, -121], [44, -141], [47, -158], [52, -160], [55, -151], [57, -138], [59, -119], [62, -79], [67, 11], [69, 44], [72, 82], [75, 105],
  [77, 114], [79, 118], [84, 120], [110, 120], [116, 114], [121, 94], [124, 76], [129, 32], [133, 1], [137, -20], [141, -33], [149, -42]];
const POINT_BACK: Track = [[31, -26], [34, -36], [37, -62], [41, -117], [43, -141], [46, -160], [55, -160], [57, -148], [59, -129], [61, -104], [63, -72], [68, 19], [71, 61], [73, 81], [75, 95], [77, 104],
  [79, 108], [83, 104], [86, 89], [88, 72], [91, 35], [93, 2], [98, -88], [100, -117], [103, -148], [105, -160], [119, -159], [124, -135], [130, -88], [134, -61], [140, -37], [145, -28], [148, -26]];
const CLICKS = [84, 104];
const RING: Track = [[0, 0, 0], [1, 18, 1], [3, 23, 1], [5, 27, .93], [6, 30, .87], [10, 34, .48], [14, 36, .2], [18, 37, .07], [20, 38, 0]]; // from the click on: radius, strength

const press = (starts: readonly number[]): Track => starts.flatMap((f) => [[f, 1], [f + 3, .81], [f + 7, .81], [f + 10, 1]]);
const round = (n: number) => +n.toFixed(2);

function keys(name: string, track: Track, css: (...values: number[]) => string) {
  const whole = [[0, ...track[0].slice(1)], ...track, [FRAMES, ...track[track.length - 1].slice(1)]];
  return `@keyframes ${name}{${whole.map(([frame, ...values]) => `${round(frame / FRAMES * 100)}%{${css(...values)}}`).join("")}}.${name}{animation:${name} 3s linear infinite}`;
}
const move = (x: number, y = 0) => `transform:translate(${round(x)}px,${round(y)}px)`;
const size = (n: number) => `transform:scale(${n})`;

const LIT = keys("glow", GLOW, (n) => `fill-opacity:${n};stroke-width:${round(THIN + (THICK - THIN) * n)}`) + keys("pop", POP, size);
const lit = (shape: string, fill = BLUE) => `<g class="pop"><${shape} class="glow" fill="${fill}"/></g>`;

function stick(side: "left" | "right", track?: Track) {
  const [x, y] = STICKS[side];
  const style = track ? keys(side, track, move) + keys(`${side}-neck`, track, (dx, dy) => move(dx * .85, dy)) : "";
  const part = (name: string, dy: number, shape: string, fill?: string) => `<g transform="translate(${x} ${y + HANGS + dy})"><g class="${name}">${lit(shape, fill)}</g></g>`;
  return { style, svg: part(`${side}-neck`, NECK, `path d="M-${CAP} 0A${CAP} ${CAP} 0 0 1 ${CAP} 0"`, "none") + part(side, 0, `circle r="${CAP}"`) };
}

function buttons() {
  const [x, y] = DPAD;
  const style = keys("dpad", DPAD_EDGES, (l, r, t, b) => `transform:translate(${(l + r) / 2}px,${(t + b) / 2}px) scale(${round(1 + (r - l) / 124)},${round(1 + (b - t) / 108)})`) +
    Object.entries(PRESSES).map(([name, starts]) => keys(name, press(starts), size)).join("");
  const svg = `<g transform="translate(${x} ${y})"><g class="dpad">${lit('circle r="60"')}<path d="M0 -43V-27M0 27V43M-43 0H-27M27 0H43"/></g></g>` +
    Object.entries(FACE).map(([name, [fx, fy]]) => `<g transform="translate(${fx} ${fy})"><g class="${name}">${lit('circle r="27"')}</g></g>`).join("");
  return { style, svg };
}

/** The triggers, which stick out behind the bumpers. The right one is pressed with every click. */
function triggers() {
  const edge = 245; // where the bumper begins
  const shape = `<path transform="translate(0 ${-edge})" d="M326 304C338 262 380 214 446 202C470 198 486 206 489 236L484 241C474 241 456 243 440 247C385 259 345 282 326 304Z" class="glow" fill="${BLUE}"/>`;
  return {
    style: keys("trigger", TRIGGER, (y) => `transform:scaleY(${round(1 - y / 47)})`),
    svg: `<g transform="translate(0 ${edge})">${shape}</g><g transform="matrix(-1 0 0 1 2000 ${edge})"><g class="trigger">${shape}</g></g>`,
  };
}

function pointer(track: Track) {
  const [x, y] = SCREEN;
  return {
    style: keys("way", track, (dx) => move(dx * TO_SCREEN)) + keys("seen", SEEN, (n) => `opacity:${n}`),
    svg: `<g class="seen"><g class="way"><path transform="translate(${x} ${y})" d="M0 0L52 19L28 29L19 53Z" fill="#fff" stroke="none"/></g></g>`,
  };
}

function rings() {
  const [x, y] = SCREEN;
  const at = `cx="${x + 120 * TO_SCREEN}" cy="${y}"`;
  return {
    style: CLICKS.map((start, i) => keys(`click${i}`, RING.map(([f, ...values]) => [f + start, ...values]), (r, n) => `r:${r}px;opacity:${n}`)).join(""),
    svg: CLICKS.map((_, i) => `<circle class="click${i}" ${at} r="0" stroke="${BLUE}" stroke-width="9"/>`).join(""),
  };
}

/** Steam's film -> what is on top of the drawing of the Atlas */
export function films(): Record<string, string> {
  const put = (...parts: { style: string; svg: string }[]) => `<style>${LIT}${parts.map((p) => p.style).join("")}</style>${parts.map((p) => p.svg).join("")}`;
  return {
    controller_generic_thumbstick_move: put(buttons(), stick("left", AROUND), stick("right", SHORT)),
    controller_generic_mouse_move_trigger_click: put(triggers(), stick("left"), stick("right", WITH_CLICKS), rings(), pointer(POINT_CLICK)),
    controller_generic_trackpad_and_thumbsticks_move: put(stick("left"), stick("right", AND_BACK), pointer(POINT_BACK)),
  };
}
