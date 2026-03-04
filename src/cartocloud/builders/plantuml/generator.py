"""
Python class generator for PlantUML objects.

Generates Python dataclass hierarchies from scanned PlantUML definitions.
"""

from dataclasses import field
from pathlib import Path

from cartocloud.builders.plantuml.models import (
    IncludePath,
    LibraryName,
    ObjectDefinition,
    ScanResult,
)

_PYTHON_KEYWORDS = {
    "False",
    "None",
    "True",
    "and",
    "as",
    "assert",
    "async",
    "await",
    "break",
    "class",
    "continue",
    "def",
    "del",
    "elif",
    "else",
    "except",
    "finally",
    "for",
    "from",
    "global",
    "if",
    "import",
    "in",
    "is",
    "lambda",
    "nonlocal",
    "not",
    "or",
    "pass",
    "raise",
    "return",
    "try",
    "while",
    "with",
    "yield",
}


class PythonClassGenerator:
    """Generates Python dataclass hierarchies from ScanResult."""

    def __init__(self, output_path: Path, base_module: str = "cartocloud.builders.plantuml.stdlib") -> None:
        """Initialize generator.

        Args:
            output_path: Root directory for generated modules
            base_module: Base Python module for imports
        """
        self.output_path = output_path
        self.base_module = base_module

    def generate(self, scan_result: ScanResult, force: bool = False) -> None:
        """Generate Python modules from scan results.

        Args:
            scan_result: Result from PlantUMLScanner.scan()
            force: Overwrite existing modules if True

        Raises:
            FileExistsError: If module file exists and force=False
            GenerationError: If code generation fails
        """
        # Create library directory
        lib_dir = self.output_path / scan_result.library
        lib_dir.mkdir(parents=True, exist_ok=True)

        # Generate __init__.py
        init_file = lib_dir / "__init__.py"
        if not force and init_file.exists():
            msg = f"File already exists: {init_file}"
            raise FileExistsError(msg)

        self._generate_library_init(scan_result, init_file)

        # Generate base class
        self._generate_library_base(scan_result, lib_dir)

        # Generate concrete classes
        for obj in scan_result.objects.values():
            self._generate_concrete_class(obj, lib_dir, force)

    def _mangle_identifier(self, name: str) -> str:
        """Handle Python reserved keywords.

        Args:
            name: Potential identifier

        Returns:
            Safe identifier
        """
        if name in _PYTHON_KEYWORDS:
            return f"{name}_"
        return name

    def _generate_class_template(self, obj: ObjectDefinition) -> str:
        """Generate Python class template for an object.

        Args:
            obj: Object definition

        Returns:
            Python code as string
        """
        mangled_name = self._mangle_identifier(obj.name)
        base_class = self._get_base_class_name(obj.library)

        # Parameters: alias, label are always required (inherited from base)
        # Positions 2 to (min_params-1) are additional required params
        # Positions min_params to (max_params-1) are optional params

        # IMPORTANT: In dataclasses, fields without defaults must come BEFORE fields with defaults.
        # Since base class has fields with defaults (children, include_path, is_container),
        # ALL new fields must have defaults.
        params = []
        param_names = []

        # Add additional required parameters (alias=0, label=1, so start at 2)
        # Since parent has default fields, these must also have defaults
        for i in range(2, obj.min_params):
            param_name = self._get_param_name(i)
            params.append(f"{param_name}: str = ''")
            param_names.append(param_name)

        # Add optional parameters
        for i in range(obj.min_params, obj.max_params):
            param_name = self._get_param_name(i)
            params.append(f"{param_name}: str | None = None")
            param_names.append(param_name)

        # Build the fields section
        fields = []
        if params:
            fields.extend(params)
        if obj.is_container:
            fields.append("is_container: bool = True")

        fields.append(f'include_path: str = "{obj.library}/{obj.include_path}"')

        fields_str = "\n    ".join(fields)

        return f'''@dataclass
class {mangled_name}({base_class}):
    """{obj.name} - {obj.include_path}"""

    {fields_str}
'''

    def _get_param_name(self, index: int) -> str:
        """Get parameter name by index.

        Args:
            index: Parameter index (0=alias, 1=label, 2=techn, 3=descr, etc.)

        Returns:
            Parameter name
        """
        # Common PlantUML stdlib parameter names
        param_names = {
            0: "alias",
            1: "label",
            2: "techn",  # technology/type (3rd param in many AWS macros)
            3: "descr",  # description (4th param, optional in many)
            4: "opt0",   # 5th param and beyond are generic optional
            5: "opt1",
            6: "opt2",
            7: "opt3",
        }
        return param_names.get(index, f"opt{index}")

    def _get_base_class_name(self, library: LibraryName) -> str:
        """Get base class name for library.

        Args:
            library: Library name

        Returns:
            Base class name
        """
        base_classes = {
            "awslib20": "AWSLib20Object",
            "awslib14": "AWSLib14Object",
            "aws": "AWSObject",
            "classy-c4": "ClassyC4Object",
        }
        return base_classes.get(library, "StdLibObject")

    def _generate_library_init(self, scan_result: ScanResult, init_file: Path) -> None:
        """Generate library __init__.py file.

        Args:
            scan_result: Scan result with objects
            init_file: Path to __init__.py
        """
        # Group objects by subdirectory
        subdir_objects: dict[str, list[str]] = {"": []}  # "" for root level

        for obj_name, obj in sorted(scan_result.objects.items()):
            mangled = self._mangle_identifier(obj_name)
            sub_dir = self._get_subdirectory_from_include(obj.include_path, scan_result.library)

            if sub_dir not in subdir_objects:
                subdir_objects[sub_dir] = []
            subdir_objects[sub_dir].append((mangled, obj_name))

        # Generate imports from subdirectories
        imports: list[str] = []
        for sub_dir, obj_list in sorted(subdir_objects.items()):
            for mangled, orig_name in obj_list:
                # Use lowercase for module filename, but also mangle if it's a keyword
                module_name = self._mangle_identifier(mangled.lower())
                if sub_dir:
                    imports.append(f"from cartocloud.builders.plantuml.stdlib.{scan_result.library}.{sub_dir}.{module_name} import {mangled}")
                else:
                    imports.append(f"from cartocloud.builders.plantuml.stdlib.{scan_result.library}.{module_name} import {mangled}")

        # Generate __all__ exports (use original class names)
        exports: list[str] = []
        for sub_dir, obj_list in sorted(subdir_objects.items()):
            for mangled, _ in obj_list:
                exports.append(f'"{mangled}"')

        # Build __all__ list with proper formatting
        if exports:
            all_list = "    " + ",\n    ".join(exports)
        else:
            all_list = "# No exports"

        content = f'''"""
{scan_result.library.upper()} library - generated from PlantUML stdlib.
"""

{chr(10).join(imports) if imports else "# No objects"}

__all__ = [
    {all_list}
]
'''
        init_file.write_text(content)

    def _generate_library_base(self, scan_result: ScanResult, lib_dir: Path) -> None:
        """Generate library-specific base class.

        Args:
            scan_result: Scan result
            lib_dir: Library directory
        """
        common_includes = scan_result.common_files
        base_name = self._get_base_class_name(scan_result.library)

        content = f'''"""
{base_name} - Base class for {scan_result.library} objects.
"""

from dataclasses import dataclass, field
from cartocloud.builders.plantuml.models import PlantUMLObject, StdLibObject

@dataclass
class {base_name}(StdLibObject):
    """Base class for {scan_result.library} objects."""

    common_includes: list[str] = field(default_factory=lambda: {common_includes!r})

    def __post_init__(self) -> None:
        self.library = "{scan_result.library}"
'''
        (lib_dir / f"{scan_result.library}.py").write_text(content)

    def _generate_concrete_class(self, obj: ObjectDefinition, lib_dir: Path, force: bool) -> None:
        """Generate concrete class file.

        Args:
            obj: Object definition
            lib_dir: Library directory
            force: Whether to overwrite existing files
        """
        mangled_name = self._mangle_identifier(obj.name)

        # Extract subdirectory structure from include path (lowercase)
        sub_dir = self._get_subdirectory_from_include(obj.include_path, obj.library)
        target_dir = lib_dir / sub_dir if sub_dir else lib_dir

        # Create directory if needed
        target_dir.mkdir(parents=True, exist_ok=True)

        # Create __init__.py in subdirectory if it doesn't exist
        init_file = target_dir / "__init__.py"
        if not init_file.exists():
            init_file.write_text(f'"""{sub_dir if sub_dir else obj.library}"""')

        # Use lowercase filename for consistency, but mangle if it's a keyword
        filename = self._mangle_identifier(mangled_name.lower())
        class_file = target_dir / f"{filename}.py"

        if not force and class_file.exists():
            msg = f"File already exists: {class_file}"
            raise FileExistsError(msg)

        template = self._generate_class_template(obj)

        # Base class is always at library root level, not in subdirectory
        # e.g., from cartocloud.builders.plantuml.stdlib.awslib20.awslib20 import AWSLib20Object
        base_import = f"cartocloud.builders.plantuml.stdlib.{obj.library}.{obj.library}"

        content = f'''"""
{obj.name} - Generated from {obj.include_path}
"""

from dataclasses import dataclass
from {base_import} import {self._get_base_class_name(obj.library)}

{template}
'''

        # Add render method stub
        render_method = self._generate_render_method(obj)
        content += render_method

        class_file.write_text(content)

        # Update parent __init__.py to export this class
        self._update_parent_init(lib_dir, sub_dir, mangled_name)

    def _get_subdirectory_from_include(self, include_path: str, library: str) -> str:
        """Extract subdirectory path from include path.

        Args:
            include_path: Include path relative to library root (e.g., "Compute/EC2")
            library: Library name (e.g., "awslib20")

        Returns:
            Subdirectory path in lowercase (e.g., "compute") or empty string
        """
        # The include_path is relative to library root (not including library prefix)
        # Format: "SubDir/ClassName" -> "subdir"
        parts = include_path.split("/")

        if len(parts) <= 1:
            return ""  # No subdirectory

        # Extract middle path(s) as subdirectory (everything except last part which is filename)
        # "Compute/EC2" -> "compute"
        # "Groups/SecurityGroup" -> "groups"
        # "Path/To/Object" -> "path/to"
        sub_parts = [p.lower() for p in parts[:-1]]
        return "/".join(sub_parts) if sub_parts else ""

    def _update_parent_init(self, lib_dir: Path, sub_dir: str, class_name: str) -> None:
        """Update parent __init__.py to export generated class.

        Args:
            lib_dir: Library directory
            sub_dir: Subdirectory path (e.g., "compute")
            class_name: Class name (mangled) to export
        """
        if sub_dir:
            # Update subdirectory __init__.py
            init_file = lib_dir / sub_dir / "__init__.py"
        else:
            # Update library root __init__.py
            init_file = lib_dir / "__init__.py"

        if not init_file.exists():
            return

        content = init_file.read_text()
        if f'"{class_name}"' in content or f"'{class_name}'" in content:
            return  # Already exported

        # Find __all__ list and add export
        if "__all__" in content:
            # Add new export to the list
            content = content.rstrip()
            if content.endswith("]"):
                # Add comma and new export before closing bracket
                content = content[:-1] + f'    "{class_name}",\n]'
                init_file.write_text(content)

    def _generate_render_method(self, obj: ObjectDefinition) -> str:
        """Generate render method for an object.

        Args:
            obj: Object definition

        Returns:
            Render method code
        """
        mangled_name = self._mangle_identifier(obj.name)

        # Build parameter list for rendering
        # PlantUML requires all parameter positions to be filled
        # Optional params that are None become empty strings ""
        param_names = []
        for i in range(obj.max_params):
            param_names.append(self._get_param_name(i))

        # For each param, generate code to get its value (or "" for None)
        param_render_code = []
        for i, pname in enumerate(param_names):
            if i == 0:  # alias - no quotes
                param_render_code.append("params = [self.alias]")
            elif i == 1:  # label - with quotes
                # Generate: params.append(f'"{self.label}"')
                param_render_code.append('params.append(f\'"{self.label}"\')')
            else:  # other params - with quotes, empty string for None
                # Generate: params.append(f'"value"') or params.append(f'""') if empty
                param_render_code.append('value = str(getattr(self, "' + pname + '", "") or "")\n'
                                        '        params.append(f\'"{value}"\' if value else \'""\')')

        # Join with newlines, each line indented at 8 spaces (2 levels of 4)
        param_lines = "\n        ".join(param_render_code)

        if obj.is_container:
            # For containers, generate nested structure with proper indentation
            # IMPORTANT: Closing brace must be on a separate line for PlantUML
            return ('    def render(self, indent: int = 0) -> str:\n'
                    '        """Render as PlantUML ' + obj.name + ' macro."""\n'
                    '        prefix = "  " * indent\n'
                    '        ' + param_lines + '\n'
                    '        header = f\'{prefix}' + mangled_name + '(\' + \', \'.join(params) + \')\'\n'
                    '        if not self.children:\n'
                    '            # Empty container: opening brace, then closing brace on separate line\n'
                    '            return f\'{header} {{\\n{prefix}}}\'\n'
                    '        lines = [f\'{header} {{\']\n'
                    '        for child in self.children:\n'
                    '            lines.append(child.render(indent + 1))\n'
                    '        # Closing brace on its own line\n'
                    '        lines.append(f\'{prefix}}}\')\n'
                    '        return "\\n".join(lines)\n')
        else:
            # For atomic objects, render as simple macro call
            return ('    def render(self, indent: int = 0) -> str:\n'
                    '        """Render as PlantUML ' + obj.name + ' macro."""\n'
                    '        ' + param_lines + '\n'
                    '        return f\'' + mangled_name + '(\' + \', \'.join(params) + \')\'\n')
