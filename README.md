<p align="center">
  <img src="https://www.nvaccess.org/files/nvda/documentation/userGuide/images/nvda.ico" alt="NVDA Logo" width="120">
</p>

# xPand

<p align="center">Type a short code, get the full text — instant AutoCorrect-style text expansion for NVDA.</p>

<p align="center"><b>author:</b> chai chaimee</p>
<p align="center"><b>url:</b> https://github.com/chaichaimee/xPand</p>

## Introduction

xPand is a lightweight text-expansion (AutoCorrect-style) add-on for NVDA. It lets you define short "codes" that stand in for longer words, phrases, or blocks of text. Whenever you're typing in a text field, you can call up xPand, type your code, and the full text is pasted in for you automatically — saving you from retyping the same things over and over.

All of your codes and their expansions are stored locally and reloaded automatically every time NVDA starts, so your shortcuts are always ready to use.

### Hot Keys

> **Control+F3**  
> Single Tap : Open the xPand AutoCorrect box (only works while focus is in a text editor field or an editable web browser field)  
> Double Tap : Open xPand Settings (manage your codes)

> [!NOTE]  
> **Note:** If you press Control+F3 (single tap) while focus is somewhere that isn't a recognized text field, xPand will simply announce "Not in an editable field" instead of opening the box.

## Features

### 1. Instant Code Expansion

This is the core feature of xPand. Here's exactly how it works, step by step:

1. Press **Control+F3** once while your cursor is in a text field or an editable web page field.
2. A small box appears asking for a **Code**.
3. Type the code you've set up (for example, the built-in default code "hw") and press Enter, or click OK.
4. xPand looks up the code. If it matches one of your saved shortcuts, the box closes immediately.
5. Behind the scenes, xPand temporarily copies your expansion text to the clipboard, and a brief moment later, pastes it into your document for you.
6. Once the paste is done, xPand automatically restores whatever was on your clipboard before, so your normal copy/paste clipboard isn't disturbed.
7. If the code you typed doesn't exist, you'll hear "Code not found" and nothing is pasted.

**How the paste itself happens** depends on where you are, so this works reliably across many kinds of applications:

- In the Windows Command Prompt / console window, xPand uses the console's own built-in paste command (since Control+V doesn't work there).
- In Rich Edit text controls (used by many Windows applications), xPand sends a direct paste instruction to the control.
- Everywhere else, xPand first tries a normal Control+V. If that doesn't seem to apply, it tries Shift+Insert instead. If neither is available, it falls back to sending a paste instruction directly to the window. As a last resort, if none of these apply, it will try re-focusing the field and attempting Control+V again a fraction of a second later.
- If every method fails, xPand will tell you "Cannot paste text. Please try manual paste (Ctrl+V)."

### 2. Smart Field Detection

Before opening the AutoCorrect box, xPand checks whether you're actually somewhere you can type. This prevents the box from popping up uselessly when you're, say, browsing a list or a menu.

**Text editor detection** recognizes standard Windows edit controls, Rich Edit controls, Scintilla-based editors (like Notepad++), and specifically recognizes common editors including Notepad, WordPad, Microsoft Word, WordPerfect, TextMaker, and Visual Basic forms — both by their window type and by the name of the running program (for example notepad.exe, winword.exe, LibreOffice Writer, or VS Code).

**Web browser field detection** first confirms you're in a supported browser (Chrome, Firefox, Edge, Brave, Opera, Safari, Internet Explorer, or a Windows Store app frame), and then runs through several checks to confirm the specific field is actually editable — including its accessibility role and state, whether it's marked as a content-editable element, whether it's a password field, or whether it simply behaves like a text box, search box, or text area. This layered approach means xPand can recognize editable fields even on websites that don't label things in a completely standard way.

### 3. Settings — Manage Your Codes

Double-tap **Control+F3** to open the xPand Settings window, where you build and maintain your list of codes. It contains a two-column list (Code and Word) plus input fields for adding new entries.

**Adding a code:** Type a Code and a Word/phrase, then click Add. If the code already exists, xPand warns you and refuses to overwrite it silently.

**Editing a code:** Select an entry and click Edit (or double-click it). Its code and text load into the input fields for you to change. Your edit is only saved — and the old entry only replaced — once you click Add again; simply closing the dialog or selecting something else after clicking Edit will not delete your original shortcut.

**Removing a code:** Select an entry and click Remove. You'll be asked to confirm before it's permanently deleted.

**Quick jump search:** While focus is on the code list, just start typing letters. xPand will jump to and announce the first code that starts with what you typed; if nothing starts with it, it looks for any code that simply contains those letters anywhere. This makes it fast to find a specific shortcut in a long list without using the mouse.

Right-click (or use the context menu key) on the Code field, Word field, or the list itself for Cut, Copy, Paste, Select All, and the Add / Edit / Remove actions.

### 4. Automatic Storage and Migration

Your codes are saved locally to a JSON file in your NVDA configuration folder, under a dedicated "ChaiChaimee" subfolder, so they persist between NVDA sessions automatically. On first use, if you have no saved codes at all, xPand creates one starter example ("hw" → "Hello World") so you can see how it works.

If you're upgrading from an older version of xPand that stored data differently, xPand handles this automatically:
1. It first checks for a shortcuts file in the new location and loads it if found.
2. If not found, it checks for an older-style JSON file in your main configuration folder and moves it into the new location.
3. If that isn't found either, it checks for an even older line-by-line ("JSONL") format, converts each entry into the current simple format, and saves it in the new location. The old file is kept as a ".backup" copy rather than being deleted, just in case.

All of this happens silently in the background — you shouldn't need to do anything when updating.

## Support Me

If this tool has made your life easier, consider fueling the next update with a small donation.

[![Support me](https://img.shields.io/badge/Donate-Support%20Me-blue?style=for-the-badge&logo=stripe)](https://buy.stripe.com/dRm9AU1xQ3Ds22N6VK1VK01)

Your support means the world. Let's build something great together

&copy; 2026 Chai Chaimee NVDA Add-on Released under GNU GPL