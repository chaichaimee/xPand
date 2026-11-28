# pasteHelpers.py

import addonHandler
import api
import core
import ui
import watchdog
from keyboardHandler import KeyboardInputGesture
from logHandler import log

addonHandler.initTranslation()


def beginPasteSequence(text):
	# The paste runs later through core.callLater so the main thread is never blocked.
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
