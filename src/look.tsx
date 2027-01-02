import { routerHook } from "@decky/api";
import { Patch, afterPatch, getFocusNavController, getGamepadNavigationTrees } from "@decky/ui";
import { ReactElement, createElement, useEffect, useRef, useState } from "react";
import { films } from "./launch-film";
import { problem } from "./log";

// Steam doesn't know the Atlas 8 and shows an Xbox Elite controller, which is what InputPlumber makes of it. Its controller test gives
// a drawing the state of every button; here that drawing becomes an Atlas 8, and the buttons get the symbols they have on it.
const ROUTE = "/controller/devicesupport/:controllerIdx";
const STYLE = "atlas-control-look";
const NAME = "Predator Atlas 8";
const USUAL_NAME = "Xbox One Elite 2 Controller";
const ELITE_2 = 46; // Steam's number for this kind of controller
const BLUE = "#1a9fff";
const GREY = "#67707b"; // in the overview of a layout, where the texts around it matter more
const steam = window as any;
let on = false;

// Drawn for this plugin from the proportions of the device. The right half is the left one mirrored.
const BODY = "M1000 249C933.3 249 681.3 249 600 249C518.7 249 533.7 248.8 512 249C490.3 249.2 483.7 248.5 470 250C456.3 251.5 444.2 253.8 430 258C415.8 262.2 399.2 268.5 385 275C370.8 281.5 356.2 289.5 345 297C333.8 304.5 327.3 312 318 320C308.7 328 295.6 334.2 289 345C282.4 355.8 281.8 370.3 278.5 385C275.2 399.7 272.9 413 269.5 433C266.1 453 261.2 481 258 505C254.8 529 252.2 553 250 577C247.8 601 245.8 625 244.5 649C243.2 673 242.8 701 242.5 721C242.2 741 242.2 755 242.5 769C242.8 783 242.9 795 244 805C245.1 815 246.8 821 249 829C251.2 837 253.3 845 257 853C260.7 861 266 870 271 877C276 884 281.2 889.8 287 895C292.8 900.2 299 904.5 305.5 908C312 911.5 319.2 914.3 326 916C332.8 917.7 336.7 917.8 346 918C355.3 918.2 369.7 917.6 382 917C394.3 916.4 405.3 915.5 420 914.5C434.7 913.5 452.8 911.8 470 911C487.2 910.2 501.3 909.8 523 909.5C544.7 909.2 520.5 909.1 600 909C679.5 908.9 933.3 909 1000 909";
const BUMPER = "M313 322C330 296 372 262 440 247C456 243 474 241 484 241L496 250C430 256 366 282 332 312Z";
const SPEAKER = "M450 766L469 786M430 766L469 806M417 772L469 826M417 792L469 846M417 812L461 858M417 832L442 858";
const FACE = [
  ["highlightNorth", 1617, 363, "M-9 -12L0 0L9 -12M0 0V12"], ["highlightWest", 1566, 416, "M-9 -12L9 12M9 -12L-9 12"],
  ["highlightEast", 1669, 416, "M-7 -12V12H2A6 6 0 0 0 2 0H-7M-7 -12H1A6 6 0 0 1 1 0"], ["highlightSouth", 1617, 468, "M-10 12L0 -12L10 12M-6 4H6"],
] as const;
const DPAD = [["highlightDPadUp", 0], ["highlightDPadRight", 90], ["highlightDPadDown", 180], ["highlightDPadLeft", 270]] as const;

// The symbols printed on the buttons, around their middle
const GUIDE_FRAME = "M-7.600 -5.300H1.500L7.600 5.300H-2.100Z";
const GUIDE_FILLED = "M-3 -5.300H1.500L7.600 5.300H3Z";
const VIEW = "M-3.500 -.200A2.200 2.200 0 0 1 -1.300 -2.400H6.300A2.200 2.200 0 0 1 8.500 -.200V5.300A2.200 2.200 0 0 1 6.300 7.500H-1.300A2.200 2.200 0 0 1 -3.500 5.300ZM4.300 -5.400A2.200 2.200 0 0 0 2.100 -7.500H-6.300A2.200 2.200 0 0 0 -8.500 -5.300V-.200A2.200 2.200 0 0 0 -6.300 2";
const PREDATOR_HALF = "M-6.300 -7.200L-5 -4.400L-2.300 -1.800L-1.300 -4.200L-.350 -4.900V3.900L-1.700 5.100L-2.600 7.200H-3.300L-3.450 .850L-4.400 -1.050V.950L-3.600 2.300L-3.800 3.450L-4.400 3.200L-6.300 1.400L-6.500 0Z";
const PREDATOR = `<path d="${PREDATOR_HALF}"/><path d="${PREDATOR_HALF}" transform="scale(-1 1)"/>`;
const MENU = "M-7.500 -5H7.500M-7.500 0H7.500M-7.500 5H7.500";

type Live = Record<string, any>;

// InputPlumber turns the Predator button into Guide, and A 80 ms later. So Guide on its own is only certain after a moment.
const CERTAIN_MS = 220;
const SHOWN_MS = 200; // after letting go, or a short press would not be seen

function useMiddleButtons(guide: boolean, south: boolean) {
  const [shown, setShown] = useState<"guide" | "predator" | null>(null);
  const both = useRef(false);
  const alone = useRef(false);
  useEffect(() => {
    if (guide && south) both.current = true;
    if (both.current) {
      alone.current = false;
      setShown(guide || south ? "predator" : null);
      if (!guide && !south) both.current = false;
      return;
    }
    if (guide) {
      alone.current = true;
      const timer = window.setTimeout(() => setShown("guide"), CERTAIN_MS);
      return () => window.clearTimeout(timer);
    }
    if (!alone.current) { setShown(null); return; }
    alone.current = false;
    setShown("guide");
    const timer = window.setTimeout(() => setShown(null), SHOWN_MS);
    return () => window.clearTimeout(timer);
  }, [guide, south]);
  return { highlightGuide: shown === "guide", highlightPredator: shown === "predator", highlightSouth: south && !guide && shown !== "predator" };
}

const FRAME = { viewBox: "225 225 1550 710", fill: "none", strokeWidth: 5, strokeLinecap: "round", strokeLinejoin: "round" } as const;

/** The Atlas 8 as SVG text, because Steam wants it as a picture in one place and as part of the page in another.
 *  film: without what the film for the start of a game draws itself. */
function atlas(p: Live) {
  const lit = (name: string) => `fill="${p[name] ? BLUE : "none"}"`;
  const stick = (side: "Left" | "Right", x: number, y: number) => {
    const at = (axis: string) => Math.max(-1, Math.min(1, Number(p[`${side.toLowerCase()}Joystick${axis}`]) || 0)) * 22;
    return `<circle cx="${x}" cy="${y}" r="64"/><circle cx="${x}" cy="${y}" r="54" opacity=".6"/>` +
      (p.film ? "" : `<circle cx="${x + at("X")}" cy="${y + at("Y")}" r="40" ${lit(`highlight${side}Stick`)}/>`);
  };
  const pill = (x: number, y: number, name: string, symbol: string) =>
    `<g transform="translate(${x + 14.5} ${y + 37.5})"><rect x="-14.5" y="-37.5" width="29" height="75" rx="14.5" ${lit(name)}/><g transform="scale(1.3)" stroke-width="1.6">${symbol}</g></g>`;
  const half = (bumper: string) => `<path d="${BUMPER}" ${lit(bumper)}/><path d="${BODY}"/><path d="${SPEAKER}" opacity=".6"/>`;
  return half("highlightLeftBumper") + `<g transform="matrix(-1 0 0 1 2000 0)">${half("highlightRightBumper")}</g>
<rect x="523" y="256" width="948" height="642" rx="8"/><rect x="546" y="284" width="904" height="567" rx="3" opacity=".6"/>
<text x="1000" y="884" text-anchor="middle" font-family="Motiva Sans,sans-serif" font-size="22" letter-spacing="5" fill="currentColor" stroke="none" opacity=".75">PREDATOR ATLAS</text>` +
    stick("Left", 375, 421) + stick("Right", 1547, 546) + '<circle cx="449" cy="555" r="69"/>' +
    DPAD.map(([name, turn]) => p[name] ? `<path transform="rotate(${turn} 449 555)" d="M449 555L406.600 512.600A60 60 0 0 1 491.400 512.600Z" fill="${BLUE}" stroke="none"/>` : "").join("") +
    '<circle cx="449" cy="555" r="60" opacity=".6"/><path d="M449 512V528M449 582V598M406 555H422M476 555H492"/>' +
    pill(479, 295, "highlightGuide", `<path d="${GUIDE_FRAME}"/><path d="${GUIDE_FILLED}" fill="currentColor"/>`) +
    pill(479, 380, "highlightSelect", `<path d="${VIEW}"/>`) +
    pill(1486, 295, "highlightPredator", `<g fill="currentColor" stroke="none">${PREDATOR}</g>`) +
    pill(1486, 380, "highlightStart", `<path d="${MENU}"/>`) +
    (p.film?.endsWith("_thumbstick_move") ? [] : FACE).map(([name, x, y, letter]) => `<g transform="translate(${x} ${y})"><circle r="27" ${lit(name)}/>${p.film ? "" : `<path d="${letter}"/>`}</g>`).join("");
}

function Drawing(props: Live) {
  const inside = atlas({ ...props, ...useMiddleButtons(!!props.highlightGuide, !!props.highlightSouth) });
  return <svg xmlns="http://www.w3.org/2000/svg" className={props.className} style={{ height: "9em" }} stroke="currentColor" {...FRAME} dangerouslySetInnerHTML={{ __html: inside }} />;
}

/** Finds Steam's drawing in what the page is about to show, whatever Steam calls it: it is the one that is told about the A button.
 *  -> whether it was there. Other controllers keep their own drawing. */
function swap(node: any, parents: any[] = []): boolean {
  if (!node || typeof node !== "object" || parents.length > 40) return false;
  if (Array.isArray(node)) return node.some((child) => swap(child, parents));
  const props = node.props;
  if (!props) return false;
  if ("highlightSouth" in props && "leftJoystickX" in props && typeof node.type === "function") {
    const beside = parents[parents.length - 1]?.props?.children;
    const title = Array.isArray(beside) && beside.find((child: any) => child?.type === "div" && child !== node && [child.props?.children].flat(3).join("").trim() === NAME);
    if (title && on) node.type = Drawing;
    return true;
  }
  return swap(props.children, [...parents, node]);
}

const pages = new Map<unknown, unknown>();
const LEVELS = 3; // Steam's page is a component in a component
let told = false;
function tell(e: unknown) { // the page is drawn many times a second
  if (!told) problem("no Atlas 8 in the controller test", e);
  told = true;
}

const plain = (type: any) => typeof type === "function" && !type.prototype?.isReactComponent;

/** Steam's page with another drawing. Whatever goes wrong, Steam's own page is what remains. */
function patched(Page: any, level = 1) {
  if (!pages.has(Page)) {
    pages.set(Page, function AtlasPage(props: Live) {
      const page = Page(props);
      try {
        if (!swap(page)) {
          if (level < LEVELS && plain(page?.type)) page.type = patched(page.type, level + 1);
          else if (on) tell("Steam's drawing was not found");
        }
      } catch (e) { tell(e); }
      return page;
    });
  }
  return pages.get(Page) as any;
}

const url = (svg: string) => `url("data:image/svg+xml,${encodeURIComponent(svg)}")`;
const picture = (width: number, inside: string) => url(`<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="32" viewBox="0 0 ${width} 32">${inside}</svg>`);
const badge = (text: string) => picture(32, `<rect x="1" y="5" width="30" height="22" rx="7" fill="#fff"/><text x="16" y="21" text-anchor="middle" font-family="Motiva Sans,sans-serif" font-weight="700" font-size="14" fill="#000">${text}</text>`);
const GUIDE = picture(32, '<circle cx="16" cy="16" r="15" fill="#fff"/>' +
  `<g transform="translate(16 16) scale(1.25)" fill="none" stroke="#000" stroke-width="1.6" stroke-linejoin="round"><path d="${GUIDE_FRAME}"/><path d="${GUIDE_FILLED}" fill="#000"/></g>`);
// Holding the Predator button is the Share button of other Xbox controllers
const PREDATOR_HOLD = picture(32, `<circle cx="16" cy="11" r="11" fill="#fff"/><g transform="translate(16 11) scale(.95)">${PREDATOR}</g>` +
  '<text x="16" y="31.500" text-anchor="middle" font-family="Motiva Sans,sans-serif" font-weight="700" font-size="9.500" fill="#fff">HOLD</text>');
const IN_USE = "data-atlas-in-use"; // what other controllers also have only changes while the Atlas is used
const image = (name: string) => `img[src$="/steaminputglyphs/${name}.svg"]`;
const SECTION = ".DialogControlsSection";
// A row or tile for a button in Steam's layout pages, and a line in the overview of a layout. Not the lists they are in
const within = (levels: number, name: string) => `.Focusable:has(${">div:not(.Focusable)".repeat(levels)}>${image(name)})`;
const row = (name: string) => within(5, name);
const line = (name: string) => `.controller_xboxelite ${within(3, name)}`;
const MISSING = ["xbox_p2", "xbox_p4"]; // the Atlas has two back buttons
const LAYOUT_HIDDEN = MISSING.flatMap((name) => [row(name), line(name)]).join();
const HIDDEN = [...MISSING.map((name) => `${SECTION}>.Focusable:has(${image(name)})`), LAYOUT_HIDDEN];
const CSS = `${image("xbox_p1")}{content:${badge("M1")}}${image("xbox_p3")}{content:${badge("M2")}}${image("xbox_button_logo")}{content:${GUIDE}}
[${IN_USE}] ${image("xbox_button_share")}{content:${PREDATOR_HOLD}}
${HIDDEN.join()}{display:none}`;

/** The Atlas 8 as a picture of its own */
const drawing = (colour: string, inside: string, viewBox: string = FRAME.viewBox) =>
  url(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="${viewBox}" color="${colour}" stroke="${colour}" fill="none" stroke-width="${FRAME.strokeWidth}" stroke-linecap="round" stroke-linejoin="round">${inside}</svg>`);

const FILM_BOX = "225 144 1550 872"; // 16:9, like the films
const LAUNCH = Object.entries(films()).map(([name, moving]) => {
  const place = `[${IN_USE}] div:has(>video>source[src*="/${name}"])`;
  return `${place}{background:${drawing("#fff", atlas({ film: name }) + moving, FILM_BOX)} center/contain no-repeat}${place}>video{opacity:0}`;
}).join("");

const OVERVIEW = "controller_config_controller_xboxelite.png";
let overview = "";
/** Where Steam puts its picture of the controller in the overview of a layout. The names in its styles change with every version. */
function findOverview(page: Document) {
  for (const sheet of Array.from(page.styleSheets)) {
    let rules: CSSRule[] = [];
    try { rules = Array.from(sheet.cssRules); } catch { continue; } // from another place
    const rule = rules.find((r) => (r as CSSStyleRule).style?.backgroundImage?.includes(OVERVIEW)) as CSSStyleRule | undefined;
    if (rule) return rule.selectorText;
  }
  return "";
}

function overviewStyle(page: Document) {
  overview = overview || findOverview(page);
  if (!overview) return "";
  return `${overview}{background-image:${drawing(GREY, atlas({}))}!important}`;
}

function documents(): Document[] {
  const popups: any[] = Array.from(steam.g_PopupManager?.GetPopups?.() ?? []);
  const pages = popups.filter((p) => /^SP /.test(p?.m_strName ?? "")).map((p) => p.m_popup?.document);
  // The Steam menu, with the layout of the running game, and quick access are windows that are not in that list
  const contexts: any[] = getFocusNavController()?.m_rgAllContexts ?? [];
  const trees: any[] = contexts.flatMap((context) => context?.m_rgGamepadNavigationTrees ?? []);
  return [...new Set([...pages, ...trees.map((tree) => tree?.m_Root?.m_element?.ownerDocument)])].filter(Boolean);
}

let focus: Patch | null = null;
/** Steam looks for the next thing to select by its place on the screen, and would find hidden ones too. */
function skipHidden() {
  if (focus) return;
  const root = getGamepadNavigationTrees()?.find((tree: any) => tree?.m_Root?.GetFocusable)?.m_Root;
  if (!root) return;
  focus = afterPatch(Object.getPrototypeOf(root), "GetFocusable", function (this: any, _: unknown[], found: string) {
    return on && found !== "none" && this.m_element?.matches?.(LAYOUT_HIDDEN) ? "none" : found;
  });
}

function inUse() {
  const index = steam.SteamUIStore?.MostRecentlyActiveControllerIndex;
  const controllers: any[] = Array.from(steam.ControllerStore?.GetControllers?.() ?? []);
  return (controllers.find((c) => c.nControllerIndex === index) ?? controllers[0])?.strName === NAME;
}

function dress() {
  const atlasInUse = on && inUse();
  for (const page of documents()) {
    page.documentElement.toggleAttribute(IN_USE, atlasInUse);
    let style = page.getElementById(STYLE);
    if (!on) { style?.remove(); continue; }
    if (!page.head) continue;
    if (!style) {
      style = page.createElement("style");
      style.id = STYLE;
      style.textContent = CSS + LAUNCH;
      page.head.append(style);
    }
    if (!style.dataset.overview) { // Steam may load its own styles later
      const more = overviewStyle(page);
      if (more) { style.textContent = CSS + LAUNCH + more; style.dataset.overview = "1"; }
    }
  }
}

/** The name Steam shows everywhere. Steam remembers it itself, and a name the user chose stays. */
function rename() {
  const controllers: any[] = Array.from(steam.ControllerStore?.GetControllers?.() ?? []).filter((c: any) => c.eControllerType === ELITE_2);
  if (on && controllers.some((c) => c.strName === NAME)) return;
  const [from, to] = on ? [USUAL_NAME, NAME] : [NAME, USUAL_NAME];
  const found = controllers.filter((c) => c.strName === from);
  if (found.length === 1) steam.SteamClient.Input.SetControllerName(found[0].nControllerIndex, to); // with two of them it could be the wrong one
}

export function setLook(value: boolean) {
  on = value;
  try { rename(); } catch (e) { problem("the controller keeps its Xbox name", e); }
  try { dress(); } catch (e) { problem("no Atlas 8 symbols", e); }
  try { if (on) skipHidden(); } catch (e) { problem("hidden buttons can be selected", e); }
}

export function watchLook() {
  const patch = routerHook.addPatch(ROUTE, (route: any) => {
    const page = route.children as ReactElement;
    if (plain(page?.type)) route.children = createElement(patched(page.type), { ...(page.props as object), key: page.key });
    return route;
  });
  const timer = window.setInterval(() => { if (on) setLook(true); }, 5000); // Steam opens its menus again after some errors
  const opened = steam.g_PopupManager?.AddPopupCreatedCallback?.(() => { // a layout can have its own window
    for (const wait of [0, 300, 1000]) window.setTimeout(() => { if (on) setLook(true); }, wait);
  });
  return () => { opened?.Unregister?.(); window.clearInterval(timer); setLook(false); focus?.unpatch(); focus = null; routerHook.removePatch(ROUTE, patch); };
}
