# Setting up units

Each unit needs your home Wi-Fi details and a name (what the other units
show, e.g. "Kitchen"). You do this once per unit from a phone or laptop.

## First-time setup

1. Power the unit (USB or a charged cell). A new unit shows **Setup** and
   a network name like `paraIntercom-3F2A`.
2. On your phone, join that Wi-Fi network (it is open, no password). A setup
   page should open by itself; if not, open a browser and go to
   `http://192.168.4.1`.
3. Enter your Wi-Fi name and password (2.4 GHz network) and a name for the
   unit (1-15 characters), then **Save and restart**.
4. The unit restarts, joins your Wi-Fi and, within a few seconds, the other
   units list it.

If the page reports a problem (for example "Enter a name for this unit: 1 to
15 characters") fix that field and save again. On battery, a unit left in setup mode goes
to sleep after 10 minutes; press the talk key to wake it.

## Using it

- **Turn the knob** to choose who to call: each unit by name, then
  **Everyone**.
- **Hold the talk key** and speak; release to stop. The screen shows
  `TALK>Kitchen`.
- An incoming call chimes and shows `From: Kitchen`. For 30 seconds after
  it ends the knob is preset to that unit, so holding the key replies.
- **Press the knob** to set the volume, turn to adjust; it closes after
  5 seconds.
- On battery the screen turns off after 10 seconds; turning or pressing the
  knob wakes it. Holding the talk key while the screen is off talks straight
  to the unit you called last. On USB the screen stays on and dims after
  30 seconds.

## Renaming a unit or changing Wi-Fi

Hold the knob pressed for **10 seconds**. The unit forgets its Wi-Fi
details and restarts in setup mode; set it up again as above (Wi-Fi details
and the new name).

## Router checklist

- **2.4 GHz is on.** The units do not use 5 GHz. A combined network name
  for both bands is fine.
- **All units on the main network**, not a guest network.
- **Client isolation / AP isolation is off** (sometimes called "wireless
  isolation" or "privacy separator"). The units talk to each other directly.
- **Broadcast/multicast is not blocked** between Wi-Fi clients (units find
  each other with a broadcast every 30 seconds).
- With mesh systems, all nodes must be part of the same network.

## Troubleshooting

| You see | Meaning | What to do |
|---------|---------|------------|
| **No answer** | The called unit did not reply within 1 second | It may be off, asleep without Wi-Fi, or out of range. Check its screen and Wi-Fi mark. |
| **Busy** | The called unit is in another call | Try again when it is free. |
| A unit missing from the list | Nothing heard from it for 2 minutes | Check it is on and connected (Wi-Fi mark `W` on its top line; `-` means not connected). Check the router list above. |
| `-` instead of `W` on the top line | Not connected to Wi-Fi | Check the router is on and 2.4 GHz is enabled; to change the Wi-Fi details, hold the knob for 10 s. |
| `LOW` before the battery % | Under 10 % | Plug it in. |
| **Charge me** and the screen goes dark | Battery empty: the unit sleeps | Plug in USB; it wakes by itself. |
| Choppy sound | Weak Wi-Fi at the unit | Move it closer to the router or a mesh node. |
