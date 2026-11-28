# fieldDetect.py

import api
import controlTypes
import textInfos
from logHandler import log


def isTextEditor():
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


def isWebBrowserField():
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
