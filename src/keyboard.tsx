// Steam's shortcut for its keyboard (Guide + X) works in games. In Steam's own menus it only closes the keyboard: to open it,
// Steam looks for a running game with its own number, and there is none. So open it there.
const STEAM_ITSELF = 769;
const STEAM_FIRST = 300; // ms. Steam gets the same message, and would close a keyboard that is already open by then
const steam = window as any;

export function watchKeyboard() {
  let timer = 0;
  const messages = steam.SteamClient?.Input?.RegisterForUserKeyboardMessages?.((message: { bChordInvoked: boolean; nAppID: number }) => {
    try {
      const main = steam.SteamUIStore.WindowStore.GamepadUIMainWindowInstance;
      const keyboard = main?.VirtualKeyboardManager;
      window.clearTimeout(timer);
      if (!message.bChordInvoked || message.nAppID !== STEAM_ITSELF || !keyboard || keyboard.IsShowingVirtualKeyboard.Value) return;
      timer = window.setTimeout(() => {
        if (keyboard.IsShowingVirtualKeyboard.Value) return;
        main.MenuStore.CloseSideMenus();
        keyboard.SetDismissOnEnterKey(true);
        keyboard.SetVirtualKeyboardVisible();
      }, STEAM_FIRST);
    } catch (e) {
      console.warn("Atlas Control: Steam's keyboard", e);
    }
  });
  return () => { window.clearTimeout(timer); messages?.unregister?.(); };
}
