"""Offline language, formatting, and Flash font-resource contracts."""
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
import unittest
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import gen_lang

FORMAT = re.compile(r'%(?:\d+\$)?[-+ #0]*(?:\*|\d+)?(?:\.(?:\*|\d+))?(?:hh|ll|[hlzjtL])?[diuoxXfFeEgGaAcsp%](?=$|[^a-z]|x%|[dhm](?:\s|\\n|$))')

INTENTIONALLY_IDENTICAL = {
    '2 MB', '4 MB', 'Atari ST', 'github_pat_...', 'PC 386', 'Actions',
    'ADB', 'Amiga', 'Arduboy', 'Commodore 64', 'DOS', 'Linux', 'ScummVM',
    'ZX Spectrum', 'TI-99/4A', 'Logcat', 'fastboot', '%.2f MB/s', '%.0f KB/s',
    'Game Boy', 'Colodore', 'BASIC',
    'BPM', 'CUE', 'DJ', 'EMP', 'NAS', 'km/h', 'm',
    '808', 'CCL', 'FM', 'GET', 'MEP', 'MyMemory',
    '%.1f %%/h', '%d/%dE', '%dC', '%dC x%d', '%s  %s +%d%%', '%s %%',
    '%s%d PCA9685', '%s, EN GPIO%d, BOOT GPIO%d', '%u h', '+%dC',
    '+10 s', '-10 s', '-12 h', '-24 h', '1 h', '12 V (30 mA)',
    '2 × %s', '2043', '24 h', '3V3 · p18', '5 h', '555', '6 h',
    'A-Z', 'A4', 'Basic', 'BLE', 'BTU', 'CAN', 'CAS', 'Cartero', 'Claude',
    'DE AD BE EF', 'DMX', 'EEPROM', 'EN / RST', 'GND · p19', 'Home Assistant',
    'Mac', 'Modbus', 'MQTT', 'PSRAM', 'PWM', 'RX GPIO%d · p%u', 'Spotlight',
    'SSH', 'TX GPIO%d · p%u', 'URL', 'USB', 'USB 3 (850 mA)', 'USB…',
    'V/div', 'Wi-Fi', 'Zigbee', '6LoWPAN (Thread)', 'n', '{{%s}} = %s', '≈ %s m', '≈ %s m · %s',
}

class Chinese(unittest.TestCase):
    def test_setup_offers_both_embedded_chinese_languages(self):
        source = (ROOT / 'components/aos_apps/aos_setup.c').read_text(encoding='utf-8')
        choices = source.split('LANGS[] = {', 1)[1].split('};', 1)[0]
        for code, name in [('zh-Hans', '简体中文'), ('zh-Hant', '繁體中文')]:
            self.assertRegex(choices, rf'\{{\s*"{code}",\s*"{name}",')

    def test_catalogue_coverage_and_format_arguments(self):
        catalogs = gen_lang.collect()
        for code in ('zh-Hans', 'zh-Hant'):
            for name, keys in catalogs.items():
                entries = gen_lang.read_pack(str(ROOT / 'lang' / code / name))
                self.assertEqual(set(keys), set(entries), (code, name))
                english = gen_lang.read_pack(str(ROOT / 'lang/en' / name))
                for key, value in entries.items():
                    self.assertTrue(value.strip(), (code, name, key))
                    self.assertEqual(FORMAT.findall(key), FORMAT.findall(value), (code, name, key, value))
                    self.assertEqual(FORMAT.findall(english[key]), FORMAT.findall(value), (code, name, key, value))
                    self.assertEqual(english[key].count(r'\n'), value.count(r'\n'), (code, name, key))

    def test_no_unreviewed_source_language_fallbacks(self):
        for code in ('zh-Hans', 'zh-Hant'):
            identical = {
                key
                for path in (ROOT / 'lang' / code).glob('*.lang')
                for key, value in gen_lang.read_pack(str(path)).items()
                if key == value
            }
            self.assertEqual(identical, INTENTIONALLY_IDENTICAL, code)

    def test_recording_label_does_not_reuse_firmware_write_translation(self):
        for code, expected in (('zh-Hans', '录屏'), ('zh-Hant', '錄屏')):
            entries = gen_lang.read_pack(str(ROOT / 'lang' / code / '_sistema.lang'))
            self.assertEqual(entries[r'grabación de pantalla\x04Grabar'], expected)
            self.assertNotEqual(entries['Grabar'], expected)

    def test_reviewed_traditional_terms_survive_regeneration(self):
        overrides = json.loads((ROOT / 'lang/zh-Hant-key-overrides.json').read_text(encoding='utf-8'))
        for name, reviewed in overrides.items():
            entries = gen_lang.read_pack(str(ROOT / 'lang/zh-Hant' / name))
            for key, value in reviewed.items():
                self.assertEqual(entries[key], value, (name, key))
        for code in ('zh-Hans', 'zh-Hant'):
            entries = gen_lang.read_pack(str(ROOT / 'lang' / code / '_sistema.lang'))
            self.assertEqual(entries['VOLUMEN'], '音量')
            self.assertEqual(entries['Bus'], '总线' if code == 'zh-Hans' else '匯流排')

    def test_font_integrity_and_all_chinese_characters(self):
        folder = ROOT / 'assets/cjk'
        data = (folder / 'cjk.bin').read_bytes()
        manifest = json.loads((folder / 'manifest.json').read_text())
        self.assertEqual(hashlib.sha256(data).hexdigest(), manifest['sha256'])
        magic, version, size, count, length, crc, reserved = struct.unpack('<8s6I', data[:32])
        self.assertEqual((magic, version, size, reserved), (b'P4CJK001', 1, 48, 0))
        self.assertEqual(length, len(data)-32)
        self.assertEqual(zlib.crc32(data[32:]), crc)
        header = (ROOT / 'components/aos_fonts/include/aos_cjk_resource.h').read_text()
        self.assertEqual(int(re.search(r'AOS_CJK_RESOURCE_CRC 0x([0-9a-f]+)u', header)[1], 16), crc)
        self.assertLess(len(data), 12 * 1024 * 1024)
        stride = 4 + size * size // 4
        self.assertEqual(length, count * stride)
        keys = [struct.unpack_from('<I', data, 32+i*stride)[0] for i in range(count)]
        self.assertEqual(keys, sorted(set(keys)))
        for variant, code in enumerate(('zh-Hans', 'zh-Hant')):
            points = set(manifest['glyphs'][code])
            common = '赵钱孙李周吴郑王' if variant == 0 else '趙錢孫李周吳鄭王'
            self.assertFalse({ord(c) for c in common} - points)
            self.assertGreater(len(points), 6500 if variant == 0 else 13000)
            self.assertEqual(points, {key & 0xffffff for key in keys if key >> 24 == variant})
            for file in (ROOT / 'lang' / code).glob('*.lang'):
                for value in gen_lang.read_pack(str(file)).values():
                    self.assertFalse({ord(c) for c in value if (0x2e80 <= ord(c) < 0xe000 or 0xff00 <= ord(c) <= 0xffef)} - points, file)

    def test_compressed_fonts_keep_chinese_fallback(self):
        folder = ROOT / 'components/aos_fonts'
        fonts = [*folder.glob('aos_inter_*.c'), *folder.glob('aos_mono_*.c')]
        self.assertTrue(fonts)
        for path in fonts:
            with self.subTest(font=path.stem):
                source = path.read_text(encoding='utf-8')
                size = path.stem.rsplit('_', 1)[1]
                self.assertIn(f'.fallback = &aos_cjk_{size},', source)
                data = source.split('glyph_bitmap_z[] = {', 1)[1].split('};', 1)[0]
                packed = bytes(int(x, 16) for x in re.findall(r'0x[0-9a-fA-F]+', data))
                length = re.search(r'sizeof glyph_bitmap_z,\s*(\d+),', source)
                self.assertEqual(len(zlib.decompress(packed)), int(length[1]))

    def test_embedded_native_catalogues_round_trip(self):
        source = (ROOT / 'components/aos_ui/aos_lang_embedded.c').read_text(encoding='utf-8')
        arrays = re.findall(r'unsigned char (\w+)\[\] = \{(.*?)\};', source, re.S)
        self.assertTrue(arrays)
        blobs = {name: zlib.decompress(bytes(map(int, re.findall(r'\d+', body))))
                 for name, body in arrays}
        keysets = dict(re.findall(r'aos_lang_column_t (\w+) = \{ (\w+),', source))
        self.assertGreater(len(arrays) - len(keysets), len(keysets))
        for code in ('en', 'de', 'zh-Hans', 'zh-Hant'):
            ident = code.replace('-', '_')
            block = re.search(r'static const aos_lang_file_t files_' + ident + r'\[\] = \{(.*?)\n\};', source, re.S)
            self.assertIsNotNone(block, code)
            files = {name: (keys, vals) for name, keys, vals in re.findall(
                r'\{ "([^"\n]+)", &(\w+), \{ (\w+),', block[1])}
            expected = {p.name for p in (ROOT / 'lang' / code).glob('*.lang')
                        if p.name != '_portal.lang' and not p.name.startswith('web.')}
            self.assertEqual(set(files), expected, code)
            for name, (keys, values) in files.items():
                entries = gen_lang.read_pack(str(ROOT / 'lang' / code / name))
                self.assertEqual(blobs[keysets[keys]], ('\n'.join(entries) + '\n').encode(), (code, name))
                self.assertEqual(blobs[values], ('\n'.join(entries.values()) + '\n').encode(), (code, name))

if __name__ == '__main__':
    unittest.main()
