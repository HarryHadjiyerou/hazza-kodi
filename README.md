# Hazza for Kodi

A fast, simple skin for films and TV. Home, Movies, TV, Favourites, Years and Search, with rows that change each time Kodi starts. For Kodi 21 (Omega) on Fire TV and Windows.

## Install it on a Fire TV

You need Kodi 21 and Red Light, already set up.

1. **Allow it.** In Kodi, go to Settings › System › Add-ons and turn on **Unknown sources**.
2. **Add the address.** Go to Settings › File manager › **Add source**. Choose **None**, type this address, name it `hazza` and press OK:

   ```
   https://harryhadjiyerou.github.io/hazza-kodi/
   ```

3. **Install the repository.** Go to Settings › Add-ons › **Install from zip file** › **hazza** and choose `repository.hazza-1.0.0.zip`.
4. **Install the skin.** Go to **Install from repository** › **Hazza Repository** › **Look and feel** › **Skin** › **Hazza** › **Install**. Kodi also installs what it needs: Hazza Helper, TMDb Helper and YouTube.
5. **Switch to it.** Kodi asks whether to switch to this skin, then whether to keep it. Choose **Yes** both times. **No** is highlighted to start with.
6. **Restart Kodi.** This finishes the setup.
7. **Set the size limits.** In Hazza, choose the cog, then Interface › Skin › **Configure skin**. Set the largest film to `15000` (15 GB) and the largest TV episode to `10000` (10 GB). Until you do, Red Light can pick a file of any size.

Kodi updates Hazza by itself after that, but it can take a day to notice a new version. To get it at once, choose the cog at the top of Home › **Add-ons**, press **Left** and choose **Check for updates**. Don't use **Versions** for this: until Kodi has checked, it only offers the version you have.

If Kodi says **Could not connect to repository**, close Kodi fully, open it again and retry from step 4.

## Using it

- **OK** on a title opens its page. **Play** starts the best source within your size limit.
- **Hold OK** on a film or episode to choose the source yourself.
- **Back** in a row returns to the tabs at the top.
- **Search** starts empty each time and shows results as you type: first the titles that are already on the device, then the rest a few seconds later.
- To take something off Continue Watching, open it from that row and choose **Remove from Continue Watching**. Your place in it is kept, and it comes back if you watch it again.
- Keep scrolling right and a row loads more titles, up to 200.

## Good to know

- Red Light's own windows, such as its source list, keep their own look.
- Rows are saved on the device, so they open at once. They are chosen when Kodi starts, and one that has never been shown takes a moment the first time. For a few minutes after Kodi starts, Hazza gets the other rows ready whenever nothing is being pressed, then stops.
- Favourites and Continue Watching come from Red Light on that device, so each device has its own. Hazza keeps a copy of Continue Watching and brings it up to date a few seconds after a video stops. The first time, it shows Trending until that copy is made.
- Clicks while you move around are Kodi's own. To silence them, go to Settings › System › Audio and set **Play GUI sounds** to **Never**.
- Hazza hosts no films or TV. Titles and artwork come from TMDb, through the TMDb Helper add-on.

## Making changes

Edit the files in `src/`, raise the version in that add-on's `addon.xml`, then run `python tools/build.py`. It writes the site in `docs/`, which GitHub Pages serves. The rows are listed in `tools/gen_rows.py`; run it after changing them.

## Licences

Hazza is based on Estuary by phil65 and Ichabod Fletchman (Team Kodi). Code is GPL 2.0 and artwork is CC BY-SA 4.0. The Inter font is under the SIL Open Font License. See [LICENSE.txt](src/skin.hazza/LICENSE.txt).
