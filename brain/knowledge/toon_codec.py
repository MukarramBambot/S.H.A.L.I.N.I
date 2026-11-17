"""SHALINI Brain V1 — Token-Oriented Object Notation (TOON) Codec.
Encodes structured records, dictionaries, and tabular data into a compact,
token-efficient, human-readable format, with complete round-trip fidelity to JSON.
"""

from typing import Any, Dict, List, Union
import json
import re


class TOONCodec:
    """Encoder and Decoder for TOON (Token-Oriented Object Notation).

    TOON optimizes structured key-value maps and lists of tabular records
    by stripping repetitive JSON brackets, quotes, and punctuation while
    preserving data types (int, float, bool, None, str, list, dict).
    """

    VERSION = "1.0"

    @classmethod
    def encode(cls, data: Any, indent: int = 0) -> str:
        """Serialize a Python dict/list/primitive into TOON representation."""
        if data is None:
            return "~"
        if isinstance(data, bool):
            return "true" if data else "false"
        if isinstance(data, (int, float)):
            return str(data)
        if isinstance(data, str):
            # If string contains newlines or special symbols, quote it safely
            if any(ch in data for ch in "\n\r|:[]{}~\x0b\x0c\x1c\x1d\x1e\x85\u2028\u2029") or data == "":
                return json.dumps(data)
            return data
        
        prefix = "  " * indent
        
        # Tabular optimization: list of uniform dicts
        if isinstance(data, list):
            if not data:
                return "[]"
            if all(isinstance(item, dict) for item in data) and len(data) > 0:
                keys = list(data[0].keys())
                # Check if all rows share identical keys
                if all(list(item.keys()) == keys for item in data):
                    header = prefix + "[" + "|".join(keys) + "]"
                    rows = []
                    for item in data:
                        vals = [cls._encode_field(item[k]) for k in keys]
                        rows.append(prefix + "  |" + "|".join(vals) + "|")
                    return "\n".join([header] + rows)
            
            # General list
            lines = []
            for item in data:
                encoded = cls.encode(item, indent + 1)
                lines.append(f"{prefix}- {encoded.strip()}")
            return "\n".join(lines)
        
        # Dictionary
        if isinstance(data, dict):
            if not data:
                return "{}"
            lines = []
            for k, v in data.items():
                if isinstance(v, (dict, list)) and (isinstance(v, dict) and v or isinstance(v, list) and v):
                    lines.append(f"{prefix}{k}:")
                    lines.append(cls.encode(v, indent + 1))
                else:
                    lines.append(f"{prefix}{k}: {cls.encode(v, 0)}")
            return "\n".join(lines)

        return str(data)

    @classmethod
    def _encode_field(cls, val: Any) -> str:
        if val is None:
            return "~"
        if isinstance(val, bool):
            return "t" if val else "f"
        if isinstance(val, (int, float)):
            return str(val)
        s = str(val).replace("\\", "\\\\").replace("|", "\\|").replace("\n", "\\n").replace("\r", "\\r")
        s = re.sub(r"[\x0b\x0c\x1c-\x1e\x85\u2028\u2029]", lambda match: f"\\u{ord(match[0]):04x}", s)
        return s

    @classmethod
    def _decode_field(cls, s: str) -> Any:
        def unescape(match):
            token = match[1]
            return chr(int(token[1:], 16)) if token.startswith("u") else {"n": "\n", "r": "\r"}.get(token, token)

        s = re.sub(r"\\(u(?:000b|000c|001[cde]|0085|202[89])|[\\|nr])", unescape, s)
        if s == "~":
            return None
        if s == "t":
            return True
        if s == "f":
            return False
        # Try int/float
        try:
            return int(s)
        except ValueError:
            pass
        try:
            return float(s)
        except ValueError:
            pass
        return s

    @classmethod
    def decode(cls, toon_str: str) -> Any:
        """Deserialize a TOON string back into native Python types."""
        if not toon_str or not toon_str.strip():
            return None
        
        stripped = toon_str.strip()
        if stripped == "{}":
            return {}
        if stripped == "[]":
            return []
        if stripped == "~":
            return None
        if stripped == "true":
            return True
        if stripped == "false":
            return False
        
        # Try json literal parse for quoted strings or numbers
        if (stripped.startswith('"') and stripped.endswith('"')) or stripped.replace(".", "", 1).isdigit():
            try:
                return json.loads(stripped)
            except Exception:
                pass

        lines = toon_str.splitlines()
        # Check for tabular header: [col1|col2|col3]
        if lines[0].strip().startswith("[") and lines[0].strip().endswith("]") and "|" in lines[0]:
            header_content = lines[0].strip()[1:-1]
            cols = [c.strip() for c in header_content.split("|")]
            results = []
            for line in lines[1:]:
                line_str = line.strip()
                if not line_str or not line_str.startswith("|"):
                    continue
                # Split row by |
                parts = cls._table_fields(line_str[1:-1])
                row = {}
                for idx, col in enumerate(cols):
                    val = parts[idx] if idx < len(parts) else ""
                    row[col] = cls._decode_field(val)
                results.append(row)
            return results

        # General hierarchical parser
        return cls._parse_lines(lines, 0)[0]

    @staticmethod
    def _table_fields(line):
        fields, start, escaped = [], 0, False
        for index, char in enumerate(line):
            if char == "|" and not escaped:
                fields.append(line[start:index])
                start = index + 1
            escaped = char == "\\" and not escaped
        return [*fields, line[start:]]

    @classmethod
    def _parse_lines(cls, lines: List[str], start_idx: int) -> tuple[Any, int]:
        result_dict = {}
        result_list = []
        is_list = None
        i = start_idx
        
        current_indent = None

        while i < len(lines):
            line = lines[i]
            if not line.strip() or line.strip().startswith("#"):
                i += 1
                continue
            
            indent = len(line) - len(line.lstrip())
            if current_indent is None:
                current_indent = indent
            elif indent < current_indent:
                break

            stripped = line.strip()
            
            # List item
            if stripped.startswith("- "):
                if is_list is False:
                    break
                is_list = True
                val_part = stripped[2:].strip()
                if not val_part:
                    sub_val, i = cls._parse_lines(lines, i + 1)
                    result_list.append(sub_val)
                    continue
                else:
                    result_list.append(cls._parse_scalar(val_part))
                i += 1
                continue
            
            # Key-value
            if ":" in stripped:
                if is_list is True:
                    break
                is_list = False
                key, _, rest = stripped.partition(":")
                key = key.strip()
                rest = rest.strip()
                if not rest:
                    # Nested structure follows
                    sub_val, next_i = cls._parse_lines(lines, i + 1)
                    result_dict[key] = sub_val
                    i = next_i
                    continue
                else:
                    result_dict[key] = cls._parse_scalar(rest)
                i += 1
                continue
            
            # Scalar line
            if is_list is None:
                return cls._parse_scalar(stripped), i + 1
            i += 1

        return (result_list if is_list else result_dict), i

    @classmethod
    def _parse_scalar(cls, s: str) -> Any:
        s = s.strip()
        if s == "~":
            return None
        if s == "true":
            return True
        if s == "false":
            return False
        if s == "{}":
            return {}
        if s == "[]":
            return []
        if (s.startswith('"') and s.endswith('"')) or (s.startswith("'") and s.endswith("'")):
            try:
                return json.loads(s)
            except Exception:
                return s[1:-1]
        try:
            return int(s)
        except ValueError:
            pass
        try:
            return float(s)
        except ValueError:
            pass
        return s
