# __init__.py
# Copyright (C) 2026 Chai Chaimee
# Licensed under GNU General Public License. See COPYING.txt for details.

import globalPluginHandler
import globalVars
import os
import api
import wx
import gui
import ui
import json
import codecs
import time
import threading
import re
import shutil
from scriptHandler import script
import textInfos
import keyboardHandler
from keyboardHandler import KeyboardInputGesture
import core
import addonHandler
import inputCore
from logHandler import log
import watchdog
import controlTypes

addonHandler.initTranslation()

# Old and new configuration paths
OLD_CONFIG_DIR = globalVars.appArgs.configPath
NEW_CONFIG_DIR = os.path.join(OLD_CONFIG_DIR, "ChaiChaimee")
# Ensure the new directory exists
os.makedirs(NEW_CONFIG_DIR, exist_ok=True)

CONFIG_FILE_JSON = os.path.join(NEW_CONFIG_DIR, "xPand.json")
OLD_CONFIG_FILE_JSON = os.path.join(OLD_CONFIG_DIR, "xPand.json")
OLD_CONFIG_FILE_JSONL = os.path.join(OLD_CONFIG_DIR, "xPand.jsonl")

class XPandData:
	
	def __init__(self):
		self.shortcuts = {}
		self.enabled = True
		self._lock = threading.RLock()
		self.load()
	
	def load(self):
		with self._lock:
			# First try to load from new JSON format
			if os.path.exists(CONFIG_FILE_JSON):
				try:
					with codecs.open(CONFIG_FILE_JSON, 'r', encoding='utf-8') as f:
						data = json.load(f)
						if isinstance(data, dict):
							self.shortcuts = data
							log.info("Loaded shortcuts from new JSON format")
							return
				except Exception as e:
					log.error(f"Error loading new JSON file: {e}")
			
			# Check for old files and migrate them
			migrated = False
			if os.path.exists(OLD_CONFIG_FILE_JSON):
				try:
					# Move the old JSON file to the new location
					shutil.move(OLD_CONFIG_FILE_JSON, CONFIG_FILE_JSON)
					log.info("Migrated old JSON file to new location")
					migrated = True
				except Exception as e:
					log.error(f"Failed to migrate old JSON file: {e}")
			
			if not migrated and os.path.exists(OLD_CONFIG_FILE_JSONL):
				try:
					# Convert old JSONL format and save to new location
					log.info("Found old JSONL format, converting and migrating")
					self.convert_old_format()
					migrated = True
				except Exception as e:
					log.error(f"Failed to convert old JSONL format: {e}")
			
			if migrated:
				# Try loading again from new location
				try:
					with codecs.open(CONFIG_FILE_JSON, 'r', encoding='utf-8') as f:
						data = json.load(f)
						if isinstance(data, dict):
							self.shortcuts = data
							log.info("Loaded shortcuts after migration")
							return
				except Exception as e:
					log.error(f"Error loading migrated JSON: {e}")
			
			# If neither exists, use defaults
			self.shortcuts = self.get_defaults()
			self.save()
	
	def convert_old_format(self):
		"""Convert from old JSONL format to new simple JSON format"""
		try:
			old_shortcuts = {}
			with codecs.open(OLD_CONFIG_FILE_JSONL, 'r', encoding='utf-8') as f:
				for line in f:
					line = line.strip()
					if line:
						try:
							entry = json.loads(line)
							for code, expansions in entry.items():
								# Extract text from old nested format [[text]]
								if isinstance(expansions, list) and expansions and isinstance(expansions[0], list):
									old_shortcuts[code] = expansions[0][0] if expansions[0] else ""
								else:
									old_shortcuts[code] = str(expansions)
						except json.JSONDecodeError:
							continue
			
			# Save in new format to new location
			self.shortcuts = old_shortcuts
			self.save()
			
			# Backup old file
			try:
				os.rename(OLD_CONFIG_FILE_JSONL, OLD_CONFIG_FILE_JSONL + ".backup")
				log.info("Converted old JSONL format to new JSON format")
			except Exception as e:
				log.error(f"Error backing up old file: {e}")
				
		except Exception as e:
			log.error(f"Error converting old format: {e}")
			self.shortcuts = self.get_defaults()
			self.save()
	
	def save(self):
		with self._lock:
			try:
				# Ensure directory exists (should already, but just in case)
				os.makedirs(NEW_CONFIG_DIR, exist_ok=True)
				with codecs.open(CONFIG_FILE_JSON, 'w', encoding='utf-8') as f:
					json.dump(self.shortcuts, f, ensure_ascii=False, indent=2)
				return True
			except Exception as e:
				log.error(f"Error saving shortcuts: {e}")
				return False
	
	def get_defaults(self):
		return {
			"hw": "Hello World"
		}
	
	def add(self, shortcut, expansion):
		with self._lock:
			self.shortcuts[shortcut] = expansion
			return self.save()
	
	def remove(self, shortcut):
		with self._lock:
			if shortcut in self.shortcuts:
				del self.shortcuts[shortcut]
				return self.save()
			return False
	
	def get(self, shortcut):
		with self._lock:
			return self.shortcuts.get(shortcut)
	
	def get_all(self):
		with self._lock:
			return self.shortcuts.copy()
	
	def toggle_enabled(self):
		with self._lock:
			self.enabled = not self.enabled
			self.save()
			return self.enabled
	
	def is_enabled(self):
		with self._lock:
			return self.enabled

# Global variables to track open dialogs
_xpand_dialog = None
_xpand_settings_dialog = None

class XPandDialog(wx.Dialog):
	
	def __init__(self, parent, xpand_data):
		super(XPandDialog, self).__init__(
			parent,
			title=_("xPand - AutoCorrect"),
			style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER
		)
		
		self.xpand_data = xpand_data
		self.SetSize((600, 400))
		self.init_ui()
		self.Centre()
		
		# Ensure dialog stays on top
		self.SetWindowStyle(self.GetWindowStyle() | wx.STAY_ON_TOP)
		self.Raise()
		self.SetFocus()
	
	def init_ui(self):
		main_sizer = wx.BoxSizer(wx.VERTICAL)
		
		# Code input field
		code_label = wx.StaticText(self, label=_("Code:"))
		main_sizer.Add(code_label, 0, wx.ALL, 5)
		
		self.code_ctrl = wx.TextCtrl(self, style=wx.TE_PROCESS_ENTER)
		self.code_ctrl.Bind(wx.EVT_TEXT_ENTER, self.on_paste)
		main_sizer.Add(self.code_ctrl, 0, wx.EXPAND | wx.ALL, 5)
		
		# Buttons
		button_sizer = wx.BoxSizer(wx.HORIZONTAL)
		
		self.ok_button = wx.Button(self, label=_("OK"))
		self.ok_button.Bind(wx.EVT_BUTTON, self.on_paste)
		button_sizer.Add(self.ok_button, 0, wx.ALL, 5)
		
		self.cancel_button = wx.Button(self, label=_("Cancel"))
		self.cancel_button.Bind(wx.EVT_BUTTON, lambda evt: self.Close())
		button_sizer.Add(self.cancel_button, 0, wx.ALL, 5)
		
		main_sizer.Add(button_sizer, 0, wx.ALIGN_CENTER | wx.ALL, 5)
		
		self.SetSizer(main_sizer)
		
		# Bind ESC key
		self.Bind(wx.EVT_CHAR_HOOK, self.on_char_hook)
		
		self.code_ctrl.SetFocus()
	
	def on_char_hook(self, event):
		key = event.GetKeyCode()
		if key == wx.WXK_ESCAPE:
			self.Close()
		else:
			event.Skip()
	
	def on_paste(self, event):
		code = self.code_ctrl.GetValue().strip()
		if not code:
			return
		
		expansion = self.xpand_data.get(code)
		if expansion is not None:
			# Close the dialog once, right here. The actual clipboard/paste
			# sequence is handed off to module-level helpers scheduled via
			# core.callLater, so it no longer touches self and can never
			# race with this Close() call (previously paste_text() also
			# called self.Destroy(), which could run before or twice
			# alongside this Close(), risking a "wrapped C/C++ object has
			# been deleted" failure).
			self.Close()
			_beginPasteSequence(str(expansion))
		else:
			ui.message(_("Code not found"))


def _beginPasteSequence(text):
	"""Copy the expansion text to the clipboard and schedule the actual
	paste action on a short delay via core.callLater. This replaces the
	previous time.sleep() calls, which blocked the main thread and risked
	triggering NVDA's watchdog (see NVDABuilderSkill Section 5.1)."""
	try:
		clipboard_backup = api.getClipData()
	except OSError:
		clipboard_backup = None
	
	try:
		api.copyToClip(text)
	except Exception as e:
		log.error(f"Error copying to clipboard: {e}")
		ui.message(_("Cannot copy to clipboard"))
		return
	
	delay = 100 if clipboard_backup is None else 10
	core.callLater(delay, _performPaste, clipboard_backup)


def _performPaste(clipboard_backup):
	try:
		api.processPendingEvents(False)
		focus = api.getFocusObject()
		
		if hasattr(focus, 'windowClassName') and focus.windowClassName == "ConsoleWindowClass":
			# Windows console window - Control+V doesn't work here
			WM_COMMAND = 0x0111
			watchdog.cancellableSendMessage(focus.windowHandle, WM_COMMAND, 0xfff1, 0)
		elif hasattr(focus, 'windowClassName') and "Rich" in focus.windowClassName and "Text" in focus.windowClassName:
			# Rich Text controls - use WM_PASTE message
			WM_PASTE = 0x0302
			watchdog.cancellableSendMessage(focus.windowHandle, WM_PASTE, 0, 0)
		else:
			# For other windows, try multiple methods; this path schedules
			# its own clipboard restore and returns early so it is never
			# scheduled twice.
			_performPasteFallback(focus, clipboard_backup)
			return
	except Exception as e:
		log.error(f"Error pasting text: {e}")
		ui.message(_("Error pasting text"))
	
	_scheduleClipboardRestore(clipboard_backup)


def _performPasteFallback(focus, clipboard_backup):
	# First try standard Ctrl+V
	try:
		KeyboardInputGesture.fromName("control+v").send()
		_scheduleClipboardRestore(clipboard_backup)
		return
	except Exception:
		pass
	
	# Try Shift+Insert as alternative
	try:
		KeyboardInputGesture.fromName("shift+insert").send()
		_scheduleClipboardRestore(clipboard_backup)
		return
	except Exception:
		pass
	
	# Last resort: use WM_PASTE if we have a window handle
	if hasattr(focus, 'windowHandle') and focus.windowHandle:
		WM_PASTE = 0x0302
		watchdog.cancellableSendMessage(focus.windowHandle, WM_PASTE, 0, 0)
		_scheduleClipboardRestore(clipboard_backup)
		return
	
	# If all else fails, focus might be in a non-standard control
	try:
		focus.setFocus()
	except Exception:
		log.error("Failed to paste text in non-standard control")
		ui.message(_("Cannot paste text. Please try manual paste (Ctrl+V)."))
		_scheduleClipboardRestore(clipboard_backup)
		return
	
	# Give the newly focused control a moment to accept input before
	# retrying, without blocking the main thread.
	core.callLater(50, _retryPasteAfterFocusChange, clipboard_backup)


def _retryPasteAfterFocusChange(clipboard_backup):
	try:
		KeyboardInputGesture.fromName("control+v").send()
	except Exception:
		log.error("Failed to paste text in non-standard control")
		ui.message(_("Cannot paste text. Please try manual paste (Ctrl+V)."))
	
	_scheduleClipboardRestore(clipboard_backup)


def _scheduleClipboardRestore(clipboard_backup):
	if clipboard_backup is not None:
		core.callLater(300, lambda: api.copyToClip(clipboard_backup))

class XPandSettingsDialog(wx.Dialog):
	
	def __init__(self, parent, xpand_data):
		super(XPandSettingsDialog, self).__init__(
			parent,
			title=_("xPand Settings"),
			style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER
		)
		
		self.xpand_data = xpand_data
		self.SetSize((700, 500))
		self.jump_word_prefix = ""
		self.last_key_time = 0.0
		self._editing_code = None
		self.init_ui()
		self.Centre()
		
		# Ensure dialog stays on top
		self.SetWindowStyle(self.GetWindowStyle() | wx.STAY_ON_TOP)
		self.Raise()
		self.SetFocus()
	
	def init_ui(self):
		main_sizer = wx.BoxSizer(wx.VERTICAL)
		
		# Code list
		list_label = wx.StaticText(self, label=_("Code list:"))
		main_sizer.Add(list_label, 0, wx.ALL, 5)
		
		self.code_list = wx.ListCtrl(
			self,
			style=wx.LC_REPORT | wx.LC_SINGLE_SEL | wx.LC_HRULES | wx.LC_VRULES
		)
		self.code_list.InsertColumn(0, _("Code"), width=200)
		self.code_list.InsertColumn(1, _("Word"), width=450)
		
		self.all_codes = []
		self.refresh_list()
		
		main_sizer.Add(self.code_list, 1, wx.EXPAND | wx.ALL, 5)
		
		# Code input
		code_input_label = wx.StaticText(self, label=_("Code:"))
		main_sizer.Add(code_input_label, 0, wx.ALL, 5)
		
		self.code_input = wx.TextCtrl(self)
		# Enable paste for code input
		self.code_input.Bind(wx.EVT_CONTEXT_MENU, self.on_context_menu_code)
		main_sizer.Add(self.code_input, 0, wx.EXPAND | wx.ALL, 5)
		
		# Word input
		word_input_label = wx.StaticText(self, label=_("Word:"))
		main_sizer.Add(word_input_label, 0, wx.ALL, 5)
		
		self.word_input = wx.TextCtrl(self, style=wx.TE_MULTILINE, size=(-1, 100))
		# Enable paste for word input
		self.word_input.Bind(wx.EVT_CONTEXT_MENU, self.on_context_menu_word)
		main_sizer.Add(self.word_input, 0, wx.EXPAND | wx.ALL, 5)
		
		# Buttons
		button_sizer = wx.BoxSizer(wx.HORIZONTAL)
		
		self.add_button = wx.Button(self, label=_("Add"))
		self.add_button.Bind(wx.EVT_BUTTON, self.on_add)
		button_sizer.Add(self.add_button, 0, wx.ALL, 5)
		
		self.edit_button = wx.Button(self, label=_("Edit"))
		self.edit_button.Bind(wx.EVT_BUTTON, self.on_edit)
		button_sizer.Add(self.edit_button, 0, wx.ALL, 5)
		
		self.remove_button = wx.Button(self, label=_("Remove"))
		self.remove_button.Bind(wx.EVT_BUTTON, self.on_remove)
		button_sizer.Add(self.remove_button, 0, wx.ALL, 5)
		
		self.close_button = wx.Button(self, label=_("Close"))
		self.close_button.Bind(wx.EVT_BUTTON, lambda evt: self.Close())
		button_sizer.Add(self.close_button, 0, wx.ALL, 5)
		
		main_sizer.Add(button_sizer, 0, wx.ALIGN_CENTER | wx.ALL, 5)
		
		self.SetSizer(main_sizer)
		
		# Bind events
		self.code_list.Bind(wx.EVT_LIST_ITEM_SELECTED, self.on_selection_changed)
		self.code_list.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.on_edit)
		self.code_list.Bind(wx.EVT_CHAR, self.on_char)
		self.code_list.Bind(wx.EVT_CONTEXT_MENU, self.on_context_menu)
		self.Bind(wx.EVT_CHAR_HOOK, self.on_char_hook)
		
		# Create context menu for list
		self.context_menu = wx.Menu()
		self.context_menu_add = self.context_menu.Append(-1, _("&Add"))
		self.context_menu_edit = self.context_menu.Append(-1, _("&Edit"))
		self.context_menu_remove = self.context_menu.Append(-1, _("&Remove"))
		
		self.Bind(wx.EVT_MENU, self.on_add, self.context_menu_add)
		self.Bind(wx.EVT_MENU, self.on_edit, self.context_menu_edit)
		self.Bind(wx.EVT_MENU, self.on_remove, self.context_menu_remove)
		
		# Create context menus for text controls
		self.context_menu_code = wx.Menu()
		self.context_menu_code_cut = self.context_menu_code.Append(-1, _("Cu&t"))
		self.context_menu_code_copy = self.context_menu_code.Append(-1, _("&Copy"))
		self.context_menu_code_paste = self.context_menu_code.Append(-1, _("&Paste"))
		self.context_menu_code.AppendSeparator()
		self.context_menu_code_select_all = self.context_menu_code.Append(-1, _("Select &All"))
		
		self.context_menu_word = wx.Menu()
		self.context_menu_word_cut = self.context_menu_word.Append(-1, _("Cu&t"))
		self.context_menu_word_copy = self.context_menu_word.Append(-1, _("&Copy"))
		self.context_menu_word_paste = self.context_menu_word.Append(-1, _("&Paste"))
		self.context_menu_word.AppendSeparator()
		self.context_menu_word_select_all = self.context_menu_word.Append(-1, _("Select &All"))
		
		self.Bind(wx.EVT_MENU, self.on_cut_code, self.context_menu_code_cut)
		self.Bind(wx.EVT_MENU, self.on_copy_code, self.context_menu_code_copy)
		self.Bind(wx.EVT_MENU, self.on_paste_code, self.context_menu_code_paste)
		self.Bind(wx.EVT_MENU, self.on_select_all_code, self.context_menu_code_select_all)
		
		self.Bind(wx.EVT_MENU, self.on_cut_word, self.context_menu_word_cut)
		self.Bind(wx.EVT_MENU, self.on_copy_word, self.context_menu_word_copy)
		self.Bind(wx.EVT_MENU, self.on_paste_word, self.context_menu_word_paste)
		self.Bind(wx.EVT_MENU, self.on_select_all_word, self.context_menu_word_select_all)
		
		self.update_button_states()
		self.code_list.SetFocus()
	
	def on_context_menu_code(self, event):
		self.code_input.PopupMenu(self.context_menu_code)
	
	def on_context_menu_word(self, event):
		self.word_input.PopupMenu(self.context_menu_word)
	
	def on_cut_code(self, event):
		self.code_input.Cut()
	
	def on_copy_code(self, event):
		self.code_input.Copy()
	
	def on_paste_code(self, event):
		self.code_input.Paste()
	
	def on_select_all_code(self, event):
		self.code_input.SelectAll()
	
	def on_cut_word(self, event):
		self.word_input.Cut()
	
	def on_copy_word(self, event):
		self.word_input.Copy()
	
	def on_paste_word(self, event):
		self.word_input.Paste()
	
	def on_select_all_word(self, event):
		self.word_input.SelectAll()
	
	def refresh_list(self, filter_text=""):
		self.code_list.DeleteAllItems()
		codes = self.xpand_data.get_all()
		
		# Simple key-value pairs
		self.all_codes = [(k, str(v)) for k, v in codes.items()]
		self.all_codes.sort(key=lambda x: x[0].lower())
		
		filtered = self.all_codes
		if filter_text:
			filter_lower = filter_text.lower()
			filtered = [(k, v) for k, v in self.all_codes 
					   if filter_lower in k.lower()]
		
		for idx, (code, expansion) in enumerate(filtered):
			index = self.code_list.InsertItem(idx, code)
			self.code_list.SetItem(index, 1, expansion)
		
		if self.code_list.GetItemCount() > 0:
			self.code_list.Select(0)
			self.code_list.Focus(0)
	
	def update_button_states(self):
		has_selection = self.code_list.GetFirstSelected() >= 0
		self.edit_button.Enable(has_selection)
		self.remove_button.Enable(has_selection)
		if hasattr(self, 'context_menu_edit'):
			self.context_menu_edit.Enable(has_selection)
		if hasattr(self, 'context_menu_remove'):
			self.context_menu_remove.Enable(has_selection)
	
	def on_selection_changed(self, event):
		self.update_button_states()
		event.Skip()
	
	def on_char(self, event):
		# Handle incremental search like Siam Center
		key_code = event.GetKeyCode()
		unicode_key = event.GetUnicodeKey()
		
		# Check if it's a printable character (not control key)
		if unicode_key != wx.WXK_NONE and unicode_key >= 32 and unicode_key != 127:
			current_time = time.time()
			char = chr(unicode_key)
			
			# Reset prefix if too much time has passed (1 second)
			if current_time - self.last_key_time > 1.0:
				self.jump_word_prefix = ""
			
			self.jump_word_prefix += char
			self.last_key_time = current_time
			
			# Find the first code starting with the prefix (case insensitive)
			found_index = -1
			for i in range(self.code_list.GetItemCount()):
				code = self.code_list.GetItemText(i, 0)
				if code.lower().startswith(self.jump_word_prefix.lower()):
					found_index = i
					break
			
			if found_index >= 0:
				self.code_list.Select(found_index)
				self.code_list.Focus(found_index)
				self.code_list.EnsureVisible(found_index)
				code_text = self.code_list.GetItemText(found_index, 0)
				expansion_text = self.code_list.GetItemText(found_index, 1)
				ui.message(_("{code}: {expansion}").format(code=code_text, expansion=expansion_text))
			else:
				# If no exact match, try partial match (contains)
				found_index = -1
				for i in range(self.code_list.GetItemCount()):
					code = self.code_list.GetItemText(i, 0)
					if self.jump_word_prefix.lower() in code.lower():
						found_index = i
						break
				
				if found_index >= 0:
					self.code_list.Select(found_index)
					self.code_list.Focus(found_index)
					self.code_list.EnsureVisible(found_index)
					code_text = self.code_list.GetItemText(found_index, 0)
					expansion_text = self.code_list.GetItemText(found_index, 1)
					ui.message(_("{code}: {expansion}").format(code=code_text, expansion=expansion_text))
				else:
					# Remove last character if no match found
					self.jump_word_prefix = self.jump_word_prefix[:-1]
					if self.jump_word_prefix:
						ui.message(_("No code starting with: {prefix}").format(prefix=self.jump_word_prefix))
					else:
						ui.message(_("No matching code"))
		else:
			# For non-printable keys (arrows, etc.), let the event propagate
			event.Skip()
	
	def on_context_menu(self, event):
		self.PopupMenu(self.context_menu)
	
	def on_char_hook(self, event):
		key = event.GetKeyCode()
		if key == wx.WXK_ESCAPE:
			self.Close()
		else:
			event.Skip()
	
	def on_add(self, event):
		code = self.code_input.GetValue().strip()
		word = self.word_input.GetValue().strip()
		
		if not code:
			wx.MessageBox(_("Please enter a code"), _("Error"), wx.OK | wx.ICON_ERROR)
			return
		
		if not word:
			wx.MessageBox(_("Please enter a word"), _("Error"), wx.OK | wx.ICON_ERROR)
			return
		
		if self._editing_code is not None:
			# Saving changes started by on_edit(). The old entry is only
			# removed here, once the new value has been confirmed, so
			# leaving edit mode without clicking Add can never lose the
			# original shortcut (previously on_edit() removed it up front).
			editing_code = self._editing_code
			if code != editing_code and self.xpand_data.get(code) is not None:
				wx.MessageBox(_("Code already exists"), _("Error"), wx.OK | wx.ICON_ERROR)
				return
			
			if code != editing_code:
				self.xpand_data.remove(editing_code)
			
			if self.xpand_data.add(code, word):
				self._editing_code = None
				self.refresh_list()
				self.code_input.SetValue("")
				self.word_input.SetValue("")
				ui.message(_("Edit Succeeded"))
			else:
				wx.MessageBox(_("Error saving changes"), _("Error"), wx.OK | wx.ICON_ERROR)
			return
		
		# Store exactly as provided
		if self.xpand_data.get(code) is not None:
			wx.MessageBox(_("Code already exists"), _("Error"), wx.OK | wx.ICON_ERROR)
			return
		
		if self.xpand_data.add(code, word):
			self.refresh_list()
			self.code_input.SetValue("")
			self.word_input.SetValue("")
			ui.message(_("Add Succeeded"))
		else:
			wx.MessageBox(_("Error adding code"), _("Error"), wx.OK | wx.ICON_ERROR)
	
	def on_edit(self, event):
		selection = self.code_list.GetFirstSelected()
		if selection >= 0:
			code = self.code_list.GetItemText(selection, 0)
			expansion = self.code_list.GetItemText(selection, 1)
			
			self.code_input.SetValue(code)
			self.word_input.SetValue(expansion)
			
			# Track which entry is being edited, but do NOT remove it yet.
			# The previous version called xpand_data.remove(code) here,
			# which meant closing the dialog or navigating away before
			# clicking Add permanently deleted the shortcut with no
			# warning. The removal (if the code changed) now happens only
			# inside on_add(), once the replacement has been confirmed.
			self._editing_code = code
			
			ui.message(_("Edit mode. Modify code and word, then click Add to save changes."))
	
	def on_remove(self, event):
		selection = self.code_list.GetFirstSelected()
		if selection >= 0:
			code = self.code_list.GetItemText(selection, 0)
			
			confirm = wx.MessageBox(
				_("Are you sure you want to delete the code '{name}'?").format(name=code),
				_("Confirm deletion"),
				wx.YES_NO | wx.ICON_QUESTION
			)
			
			if confirm == wx.YES:
				if self.xpand_data.remove(code):
					self.refresh_list()
					self.code_input.SetValue("")
					self.word_input.SetValue("")
					ui.message(_("Code removed"))
				else:
					wx.MessageBox(_("Error removing code"), _("Error"), wx.OK | wx.ICON_ERROR)

class GlobalPlugin(globalPluginHandler.GlobalPlugin):
	
	def __init__(self):
		super(GlobalPlugin, self).__init__()
		self.xpand_data = XPandData()
		self.last_gesture_time = 0
		self.gesture_count = 0
		# Liveness flag checked by process_gesture(), which is scheduled via
		# core.callLater(); guards against a pending call firing after
		# terminate() (see NVDABuilderSkill Section 5.14).
		self._isActive = True
		log.info("xPand AutoCorrect loaded")
	
	@script(
		description=_("Open xPand AutoCorrect"),
		category="xPand",
		gesture="kb:control+f3"
	)
	def script_openXPand(self, gesture):
		current_time = time.time()
		
		# Count gestures for double tap detection
		self.gesture_count += 1
		
		# Schedule gesture processing with delay to detect double tap
		core.callLater(300, self.process_gesture, current_time)
	
	def process_gesture(self, gesture_time):
		if not self._isActive:
			return
		
		if self.gesture_count == 1:
			# Single tap - open main dialog if in text editor or web browser
			if self.is_text_editor() or self.is_web_browser_field():
				self.open_xpand_dialog()
			else:
				ui.message(_("Not in an editable field"))
		elif self.gesture_count >= 2:
			# Double tap - open settings
			self.open_xpand_settings()
		
		# Reset gesture count
		self.gesture_count = 0
	
	def open_xpand_dialog(self):
		global _xpand_dialog
		
		def show_dialog():
			global _xpand_dialog
			
			try:
				if not wx.IsMainThread():
					wx.CallAfter(show_dialog)
					return
				
				# Close existing dialog if open
				if _xpand_dialog:
					try:
						_xpand_dialog.Close()
						_xpand_dialog.Destroy()
					except Exception as e:
						log.debugWarning(f"Error closing existing xPand dialog: {e}")
					_xpand_dialog = None
				
				# Create new dialog
				_xpand_dialog = XPandDialog(gui.mainFrame, self.xpand_data)
				_xpand_dialog.Bind(wx.EVT_CLOSE, self.on_xpand_dialog_close)
				gui.runScriptModalDialog(_xpand_dialog)
				
			except Exception as e:
				log.error(f"Error opening xPand dialog: {e}")
				ui.message(_("Error opening xPand"))
		
		wx.CallAfter(show_dialog)
	
	def open_xpand_settings(self):
		global _xpand_settings_dialog
		
		def show_dialog():
			global _xpand_settings_dialog
			
			try:
				if not wx.IsMainThread():
					wx.CallAfter(show_dialog)
					return
				
				# Close existing dialog if open
				if _xpand_settings_dialog:
					try:
						_xpand_settings_dialog.Close()
						_xpand_settings_dialog.Destroy()
					except Exception as e:
						log.debugWarning(f"Error closing existing xPand settings dialog: {e}")
					_xpand_settings_dialog = None
				
				# Create new dialog
				_xpand_settings_dialog = XPandSettingsDialog(gui.mainFrame, self.xpand_data)
				_xpand_settings_dialog.Bind(wx.EVT_CLOSE, self.on_xpand_settings_close)
				gui.runScriptModalDialog(_xpand_settings_dialog)
				
			except Exception as e:
				log.error(f"Error opening xPand settings: {e}")
				ui.message(_("Error opening xPand settings"))
		
		wx.CallAfter(show_dialog)
	
	def on_xpand_dialog_close(self, event):
		global _xpand_dialog
		_xpand_dialog = None
		event.Skip()
	
	def on_xpand_settings_close(self, event):
		global _xpand_settings_dialog
		_xpand_settings_dialog = None
		event.Skip()
	
	@script(
		description=_("Open xPand Settings"),
		category="xPand"
	)
	def script_openSettings(self, gesture):
		self.open_xpand_settings()
	
	def is_text_editor(self):
		"""Check if focused application is a text editor"""
		try:
			focus = api.getFocusObject()
			if not focus:
				return False
			
			# Check if we can get text info (indicates editable field)
			try:
				text_info = focus.makeTextInfo(textInfos.POSITION_CARET)
				if text_info:
					return True
			except Exception:
				# Expected for non-text-editable objects; not an error condition.
				pass
			
			# Check window class names for common text editors
			window_class = getattr(focus, 'windowClassName', '').lower()
			
			# Common text editor window classes
			text_editor_classes = [
				'edit',  # Standard Windows edit control
				'richedit',  # Rich edit control
				'richedit20a', 'richedit20w',  # Rich edit versions
				'richedit50w',  # Office rich edit
				'scintilla',  # Scintilla-based editors (Notepad++, etc.)
				'notepad',  # Notepad
				'wordpad',  # WordPad
				'w_word',  # Microsoft Word
				'opusapp',  # WordPerfect
				'w_frame',  # WordPerfect
				'thunderrt6formdc',  # Visual Basic forms
				'tworddocument',  # TextMaker
			]
			
			# Check if window class contains any text editor identifier
			for editor_class in text_editor_classes:
				if editor_class in window_class:
					return True
			
			# Additional check for process names
			try:
				process_name = getattr(focus, 'processName', '').lower()
				text_editor_processes = [
					'notepad.exe',
					'wordpad.exe',
					'winword.exe',
					'writer.exe',  # LibreOffice Writer
					'soffice.exe',  # LibreOffice
					'code.exe',  # VS Code
					'notepad++.exe',
					'wordview.exe',  # Word Viewer
				]
				
				for editor_process in text_editor_processes:
					if editor_process in process_name:
						return True
			except Exception:
				# Expected if processName is unavailable for this object.
				pass
			
			return False
			
		except Exception as e:
			log.error(f"Error checking text editor: {e}")
			return False

	def is_web_browser_field(self):
		"""Check if focused field is in a web browser and is editable"""
		try:
			focus = api.getFocusObject()
			if not focus:
				return False
			
			# Check if we're in a web browser
			window_class = getattr(focus, 'windowClassName', '').lower()
			process_name = getattr(focus, 'processName', '').lower()
			
			# Common web browser process names and window classes
			web_browsers = [
				'chrome.exe', 'firefox.exe', 'msedge.exe', 'brave.exe',
				'opera.exe', 'safari.exe', 'iexplore.exe', 'applicationframehost.exe'
			]
			
			is_browser = any(browser in process_name for browser in web_browsers)
			
			# Also check window class for browser identifiers
			browser_window_classes = [
				'chrome_widgetwin', 'mozillawindowclass', 'ieframe',
				'applicationframewindow', 'operawindowclass'
			]
			
			is_browser = is_browser or any(cls in window_class for cls in browser_window_classes)
			
			if not is_browser:
				return False
			
			# Check if the focused element is editable
			# First try to get text info - this is the most reliable method
			try:
				text_info = focus.makeTextInfo(textInfos.POSITION_CARET)
				if text_info:
					return True
			except Exception:
				# Expected for non-text-editable objects; not an error condition.
				pass
			
			# Look for specific roles that indicate editable fields
			editable_roles = [
				controlTypes.Role.EDITABLETEXT,
				controlTypes.Role.TEXTFRAME,
			]
			
			# Check if focus has editable role
			if hasattr(focus, 'role') and focus.role in editable_roles:
				return True
			
			# Check for specific states that indicate editable fields
			if hasattr(focus, 'states'):
				# EDITABLE state indicates the field can be edited
				if controlTypes.State.EDITABLE in focus.states:
					return True
				
				# FOCUSED and FOCUSABLE states often indicate editable fields in browsers
				if (controlTypes.State.FOCUSED in focus.states and 
					controlTypes.State.FOCUSABLE in focus.states):
					return True
			
			# Additional check for common web element roles and attributes
			# Many web form fields will have these characteristics
			try:
				# Check for specific IAccessible roles that indicate editable fields
				if hasattr(focus, 'IAccessibleObject'):
					acc_role = focus.IAccessibleObject.accRole(0)
					# ROLE_SYSTEM_TEXT = 0x2A
					if acc_role == 0x2A:
						return True
			except Exception:
				# Expected if the IAccessible COM property is unavailable.
				pass
			
			# Check for specific ARIA roles or attributes that indicate editable fields
			if hasattr(focus, 'IA2Attributes'):
				attributes = focus.IA2Attributes
				if attributes:
					# Look for contenteditable="true" or roles that indicate editable text
					for attr in attributes:
						if isinstance(attr, dict):
							for key, value in attr.items():
								if ('contenteditable' in key.lower() and 'true' in value.lower()) or \
								   ('role' in key.lower() and any(editable_role in value.lower() for editable_role in ['textbox', 'searchbox', 'combobox', 'textarea'])):
									return True
						elif isinstance(attr, str):
							if ('contenteditable' in attr and 'true' in attr) or \
							   ('role' in attr and any(editable_role in attr for editable_role in ['textbox', 'searchbox', 'combobox', 'textarea'])):
								return True
			
			# Check if the control is a password field (common in login forms)
			if hasattr(focus, 'IA2Attributes'):
				attributes = focus.IA2Attributes
				if attributes:
					for attr in attributes:
						if isinstance(attr, dict):
							for key, value in attr.items():
								if 'type' in key.lower() and 'password' in value.lower():
									return True
						elif isinstance(attr, str):
							if 'type' in attr and 'password' in attr:
								return True
			
			# Final check - if it's a browser and we can type, allow it
			# This is a more permissive check for browser input fields
			try:
				# Check if the object has a value attribute (common for input fields)
				if hasattr(focus, 'value'):
					return True
				
				# Check if it's a search field or text area
				if hasattr(focus, 'role'):
					role_name = controlTypes.role._roleLabels.get(focus.role, "")
					if any(name in role_name.lower() for name in ['edit', 'text', 'search', 'input']):
						return True
			except Exception:
				# Expected if these speculative attributes are unavailable.
				pass
			
			return False
			
		except Exception as e:
			log.error(f"Error checking web browser field: {e}")
			return False

	def terminate(self):
		global _xpand_dialog, _xpand_settings_dialog
		
		# Stop process_gesture() from acting on any core.callLater call that
		# was already scheduled and fires after this point.
		self._isActive = False
		
		# Close any open dialogs
		if _xpand_dialog:
			try:
				_xpand_dialog.Close()
				_xpand_dialog.Destroy()
			except Exception as e:
				log.debugWarning(f"Error closing xPand dialog during terminate: {e}")
			_xpand_dialog = None
		
		if _xpand_settings_dialog:
			try:
				_xpand_settings_dialog.Close()
				_xpand_settings_dialog.Destroy()
			except Exception as e:
				log.debugWarning(f"Error closing xPand settings dialog during terminate: {e}")
			_xpand_settings_dialog = None
			
		log.info("xPand AutoCorrect terminated")
		super(GlobalPlugin, self).terminate()
