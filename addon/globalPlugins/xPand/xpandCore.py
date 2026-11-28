# xpandCore.py

import time

import addonHandler
import core
import globalPluginHandler
import gui
import ui
import wx
from logHandler import log
from scriptHandler import script

from . import fieldDetect
from .xpandData import XPandData
from .xpandDialogs import XPandDialog, XPandSettingsDialog

addonHandler.initTranslation()

# Global variables to track open dialogs
_xpand_dialog = None
_xpand_settings_dialog = None

class GlobalPlugin(globalPluginHandler.GlobalPlugin):
	
	def __init__(self):
		super(GlobalPlugin, self).__init__()
		self.xpand_data = XPandData()
		self.last_gesture_time = 0
		self.gesture_count = 0
		# process_gesture() is scheduled with core.callLater and can still fire
		# after terminate(); this flag makes it a no-op by then.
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
			if fieldDetect.isTextEditor() or fieldDetect.isWebBrowserField():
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
