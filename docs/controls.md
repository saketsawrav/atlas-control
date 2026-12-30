[Back to the README](../README.md) · Previous: [Lights](lights.md) · Next: [OptiScaler](optiscaler.md)

# Controls

- [Turn off the built-in controller](#turn-off-the-built-in-controller)
- [Change buttons](#change-buttons)
- [Vibration](#vibration)

## Turn off the built-in controller

<img src="../images/docs/controller.jpg" width="280" align="top" alt="The switch for the built-in controller">

For playing with another controller, for example on a TV. Steam and games see the built-in one as unplugged. The touch screen, volume and power buttons keep working.

It comes back by itself:

- when the other controller disconnects
- after a restart, or when the plugin stops
- after 15 seconds if no other controller is connected, unless you choose **Keep it off**

This is new and has not been tried on a real device yet, so save your game first.

## Change buttons

<img src="../images/docs/buttons.jpg" width="280" align="top" alt="A changed button and the list of changes">

1. Choose a **Button**.
2. Choose what it **works as**.
3. Try it, and choose to keep it. **Without an answer, the buttons go back by themselves after 15 seconds.**

You can change the face buttons, bumpers, stick presses, D-pad, back buttons (M1 and M2), View, Menu, Guide and the Predator button.

- A button can also open the Steam menu, quick access menu or on-screen keyboard, take a screenshot, or do nothing.
- **M1 and M2** do what the controller has stored for them until you choose something here. They can be one button, LT or RT, or **up to three buttons pressed together**: choose the first one, then **Together with**. The controller gets its own setting back when the plugin stops.
- **Guide (tap):** Bazzite only notices when Guide is held. Choose **Steam menu (Guide)** here to make a short press work too.
- **Steam Input:** let M1 work as **M1 (for Steam Input)**, and M2 as **M2 (for Steam Input)**. Steam then sees them as back buttons, and you can give them anything Steam Input offers, for each game. With any other choice, Steam sees the button you chose here.
- **On-screen keyboard** presses Guide + X, which is Steam's own shortcut. Press it again to close the keyboard.
- **Tap and hold:** View, Menu and the Predator button can do something else when you hold them for half a second. A short press then works when you let go, and games can't see that button being held.
- **Swap the two** also gives the other button this one's job.
- **All buttons back to normal** undoes everything.

This needs InputPlumber, which Bazzite has.

## Vibration

<img src="../images/docs/vibration.jpg" width="280" align="top" alt="Vibration strength, softer mode and tests">

- **Strength** is set in the controller itself. 50 % is the factory setting.
- **Softer** runs the motors in short bursts, for when the lowest strength is still too much.
- **Test the motors** runs the left one, the right one, then both. **Test as a game** does the same, the way games send it.
