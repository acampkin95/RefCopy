"""
CSV Validation Engine for NLP Module
Provides comprehensive validation and data quality checks for message data
"""

import csv
import logging
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    import chardet
    import pandas as pd
    HAS_PANDAS = True
except ImportError:
    HAS_PANDAS = False

logger = logging.getLogger(__name__)


@dataclass
class ValidationResult:
    """Container for validation results"""
    is_valid: bool = True
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    info: List[str] = field(default_factory=list)
    statistics: Dict[str, Any] = field(default_factory=dict)
    encoding: str = "utf-8"
    delimiter: str = ","
    column_mapping: Dict[str, str] = field(default_factory=dict)

    def add_error(self, message: str) -> None:
        """Add error and mark as invalid"""
        self.errors.append(message)
        self.is_valid = False

    def add_warning(self, message: str) -> None:
        """Add warning (doesn't affect validity)"""
        self.warnings.append(message)

    def add_info(self, message: str) -> None:
        """Add informational message"""
        self.info.append(message)

    def get_summary(self) -> str:
        """Get validation summary as string"""
        lines = []
        lines.append(f"Validation {'PASSED' if self.is_valid else 'FAILED'}")
        lines.append(f"Encoding: {self.encoding}")
        lines.append(f"Delimiter: {repr(self.delimiter)}")

        if self.errors:
            lines.append(f"\nErrors ({len(self.errors)}):")
            for error in self.errors:
                lines.append(f"  X {error}")

        if self.warnings:
            lines.append(f"\nWarnings ({len(self.warnings)}):")
            for warning in self.warnings:
                lines.append(f"  ! {warning}")

        if self.info:
            lines.append(f"\nInfo ({len(self.info)}):")
            for info in self.info:
                lines.append(f"  * {info}")

        if self.statistics:
            lines.append("\nStatistics:")
            for key, value in self.statistics.items():
                lines.append(f"  • {key}: {value}")

        return "\n".join(lines)


class CSVValidator:
    """Comprehensive CSV validation for message data"""

    # Formula injection prefixes
    FORMULA_INJECTION_PREFIXES = ('=', '+', '-', '@', '\t', '\r', '\n')

    # Required columns (flexible naming)
    REQUIRED_COLUMNS = {
        'date': ['Date', 'date', 'DATE', 'Message Date', 'Timestamp'],
        'time': ['Time', 'time', 'TIME', 'Message Time'],
        'sender': ['Sender Name', 'Sender', 'From', 'Author', 'Speaker'],
        'text': ['Text', 'Message', 'Content', 'Body', 'Message Text'],
    }

    # Optional but useful columns
    OPTIONAL_COLUMNS = {
        'sender_number': ['Sender Number', 'Phone', 'Number'],
        'recipients': ['Recipients', 'To', 'Recipient'],
        'attachment': ['Attachment', 'Attachments', 'Media'],
        'type': ['Type', 'Message Type', 'Category'],
        'service': ['Service', 'Platform', 'Source'],
    }

    def __init__(self, auto_correct: bool = True) -> None:
        """Initialize validator

        Args:
            auto_correct: Whether to attempt auto-correction of common issues
        """
        self.auto_correct = auto_correct

    def validate_file(self, file_path: str) -> Tuple[ValidationResult, Optional[Any]]:
        """Validate CSV file comprehensively

        Args:
            file_path: Path to CSV file

        Returns:
            Tuple of (ValidationResult, DataFrame or None if invalid)
        """
        if not HAS_PANDAS:
            raise ImportError("pandas is required for CSV validation. Install with: pip install pandas")

        result = ValidationResult()
        path = Path(file_path)

        # Check file existence
        if not path.exists():
            result.add_error(f"File not found: {file_path}")
            return result, None

        if not path.suffix.lower() == '.csv':
            result.add_warning(f"File extension is not .csv: {path.suffix}")

        # Detect encoding
        encoding = self._detect_encoding(path)
        result.encoding = encoding
        result.add_info(f"Detected encoding: {encoding}")

        # Detect delimiter
        delimiter = self._detect_delimiter(path, encoding)
        result.delimiter = delimiter
        result.add_info(f"Detected delimiter: {repr(delimiter)}")

        # Load data
        try:
            df = pd.read_csv(path, encoding=encoding, delimiter=delimiter)
            result.statistics['row_count'] = len(df)
            result.statistics['column_count'] = len(df.columns)
            result.add_info(f"Loaded {len(df)} rows with {len(df.columns)} columns")
        except Exception as e:
            result.add_error(f"Failed to load CSV: {e}")
            return result, None

        # Validate columns
        self._validate_columns(df, result)

        # Validate data quality
        self._validate_data_quality(df, result)

        # Check for formula injection
        self._check_formula_injection(df, result)

        return result, df if result.is_valid else None

    @staticmethod
    def _detect_encoding(file_path: Path) -> str:
        """Detect file encoding"""
        try:
            if not HAS_PANDAS:
                return 'utf-8'

            with open(file_path, 'rb') as f:
                raw_data = f.read(10000)
                result = chardet.detect(raw_data)
                encoding = result.get('encoding', 'utf-8')
                return encoding or 'utf-8'
        except Exception:
            return 'utf-8'

    @staticmethod
    def _detect_delimiter(file_path: Path, encoding: str = 'utf-8') -> str:
        """Detect CSV delimiter"""
        try:
            with open(file_path, 'r', encoding=encoding) as f:
                sample = f.read(1024)
                sniffer = csv.Sniffer()
                delimiter = sniffer.sniff(sample).delimiter
                return delimiter
        except Exception:
            return ','

    def _validate_columns(self, df: Any, result: ValidationResult) -> None:
        """Validate required columns are present"""
        columns = df.columns.tolist()

        # Check required columns
        for required, possibilities in self.REQUIRED_COLUMNS.items():
            found = None
            for possible in possibilities:
                if possible in columns:
                    found = possible
                    result.column_mapping[required] = found
                    break

            if not found:
                result.add_error(f"Missing required column '{required}'. Expected one of: {possibilities}")

        # Check optional columns
        for optional, possibilities in self.OPTIONAL_COLUMNS.items():
            for possible in possibilities:
                if possible in columns:
                    result.column_mapping[optional] = possible
                    break

    def _validate_data_quality(self, df: Any, result: ValidationResult) -> None:
        """Validate data quality"""
        # Check for empty values in required columns
        for required, mapped_col in result.column_mapping.items():
            if required in self.REQUIRED_COLUMNS and mapped_col in df.columns:
                empty_count = df[mapped_col].isna().sum()
                if empty_count > 0:
                    pct = (empty_count / len(df)) * 100
                    if pct > 10:
                        result.add_warning(f"Column '{mapped_col}': {pct:.1f}% empty values")

        # Check row count
        if len(df) == 0:
            result.add_error("CSV is empty (no data rows)")

    def _check_formula_injection(self, df: Any, result: ValidationResult) -> None:
        """Check for formula injection attempts"""
        vulnerable_cells = []

        for col in df.columns:
            for idx, value in df[col].items():
                if isinstance(value, str) and value.startswith(self.FORMULA_INJECTION_PREFIXES):
                    vulnerable_cells.append(f"Row {idx}, Column {col}")

        if vulnerable_cells:
            result.add_warning(f"Potential formula injection detected in {len(vulnerable_cells)} cells")
            logger.warning(f"Formula injection risk in: {vulnerable_cells[:5]}")
