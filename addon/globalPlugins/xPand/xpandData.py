# xpandData.py

import codecs
import json
import os
import shutil
import threading

import globalVars
from logHandler import log

CONFIG_ROOT = globalVars.appArgs.configPath
VENDOR_DIR = os.path.join(CONFIG_ROOT, "ChaiChaimee")
DATA_DIR = os.path.join(VENDOR_DIR, "xPand")
CONFIG_FILE_JSON = os.path.join(DATA_DIR, "xPand.json")
# Newest legacy layout first: the file used to live beside the vendor folder
# contents, and before that directly in the NVDA configuration folder.
LEGACY_JSON_PATHS = (
	os.path.join(VENDOR_DIR, "xPand.json"),
	os.path.join(CONFIG_ROOT, "xPand.json"),
)
LEGACY_JSONL_PATH = os.path.join(CONFIG_ROOT, "xPand.jsonl")


def _readShortcutsFile(path):
	if not os.path.isfile(path):
		return None
	try:
		with codecs.open(path, "r", encoding="utf-8") as f:
			data = json.load(f)
	except (OSError, ValueError) as e:
		log.error(f"xPand: cannot read {path}: {e}")
		return None
	if not isinstance(data, dict):
		log.error(f"xPand: unexpected content in {path}")
		return None
	return data


def _ensureDataDir():
	try:
		os.makedirs(DATA_DIR, exist_ok=True)
	except OSError as e:
		log.error(f"xPand: cannot create {DATA_DIR}: {e}")
		return False
	return True


def _removeLegacyFile(legacyPath):
	if os.path.isfile(legacyPath):
		os.remove(legacyPath)
		log.info(f"xPand: removed old file {legacyPath}")


def _migrateLegacyJson():
	# A destination that already holds readable data wins and the stale legacy copy
	# is only deleted. A legacy file that cannot be parsed is never deleted.
	for legacyPath in LEGACY_JSON_PATHS:
		if not os.path.isfile(legacyPath):
			continue
		if _readShortcutsFile(legacyPath) is None:
			log.warning(f"xPand: unreadable legacy file left in place: {legacyPath}")
			continue
		try:
			if _readShortcutsFile(CONFIG_FILE_JSON) is None:
				shutil.copy2(legacyPath, CONFIG_FILE_JSON)
				if _readShortcutsFile(CONFIG_FILE_JSON) is None:
					log.error(f"xPand: copy of {legacyPath} could not be verified, old file kept")
					continue
				log.info(f"xPand: moved {legacyPath} to {CONFIG_FILE_JSON}")
			_removeLegacyFile(legacyPath)
		except OSError as e:
			log.error(f"xPand: migration of {legacyPath} failed: {e}")


class XPandData:
	
	def __init__(self):
		self.shortcuts = {}
		self.enabled = True
		self._lock = threading.RLock()
		self.load()

	def load(self):
		with self._lock:
			if _ensureDataDir():
				_migrateLegacyJson()
			
			data = _readShortcutsFile(CONFIG_FILE_JSON)
			if data is not None:
				self.shortcuts = data
				log.info("Loaded shortcuts from xPand.json")
				return
			
			if os.path.isfile(LEGACY_JSONL_PATH):
				log.info("Found old JSONL format, converting and migrating")
				self.convert_old_format()
				return
			
			# If neither exists, use defaults
			self.shortcuts = self.get_defaults()
			self.save()
	
	def convert_old_format(self):
		"""Convert from old JSONL format to new simple JSON format"""
		try:
			old_shortcuts = {}
			with codecs.open(LEGACY_JSONL_PATH, 'r', encoding='utf-8') as f:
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
				os.rename(LEGACY_JSONL_PATH, LEGACY_JSONL_PATH + ".backup")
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
				os.makedirs(DATA_DIR, exist_ok=True)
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
