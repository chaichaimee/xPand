# xpandDialogs.py

import time

import addonHandler
import ui
import wx

from .pasteHelpers import beginPasteSequence

addonHandler.initTranslation()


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
			beginPasteSequence(str(expansion))
		else:
			ui.message(_("Code not found"))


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
		# Incremental search: typed characters jump to the matching code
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
