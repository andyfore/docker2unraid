"""Unraid dockerMan user template XML."""

from __future__ import annotations

import copy
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

TEMPLATES_USER_DIR = "/boot/config/plugins/dockerMan/templates-user"


@dataclass
class Config:
    name: str = ""
    target: str = ""
    default: str = ""
    mode: str = ""
    description: str = ""
    type: str = ""
    display: str = ""
    required: bool = False
    mask: bool = False
    value: str = ""


@dataclass
class Template:
    version: str = "2"
    name: str = ""
    repository: str = ""
    registry: str = ""
    network: str = ""
    webui: str = ""
    icon: str = ""
    shell: str = ""
    privileged: bool = False
    extra_params: str = ""
    post_args: str = ""
    overview: str = ""
    configs: list[Config] = field(default_factory=list)

    def copy(self) -> Template:
        return copy.deepcopy(self)


def template_filename(container_name: str) -> str:
    safe = Path(container_name).name
    return f"my-{safe}.xml"


def _attr_bool(val: str | None) -> bool:
    return (val or "").lower() == "true"


def _set_bool_attr(elem: ET.Element, name: str, value: bool) -> None:
    elem.set(name, "true" if value else "false")


def load_template_string(content: str) -> Template:
    root = ET.fromstring(content)
    return _parse_template_root(root)


def load_template(path: str | Path) -> Template:
    root = ET.parse(path).getroot()
    return _parse_template_root(root)


def _parse_template_root(root: ET.Element) -> Template:
    t = Template(version=root.get("version", "2"))
    for tag, attr in (
        ("Name", "name"),
        ("Repository", "repository"),
        ("Registry", "registry"),
        ("Network", "network"),
        ("WebUI", "webui"),
        ("Icon", "icon"),
        ("Shell", "shell"),
        ("ExtraParams", "extra_params"),
        ("PostArgs", "post_args"),
        ("Overview", "overview"),
    ):
        el = root.find(tag)
        if el is not None and el.text:
            setattr(t, attr, el.text)
    priv = root.find("Privileged")
    if priv is not None:
        t.privileged = _attr_bool(priv.text)

    for cfg_el in root.findall("Config"):
        t.configs.append(
            Config(
                name=cfg_el.get("Name", ""),
                target=cfg_el.get("Target", ""),
                default=cfg_el.get("Default", ""),
                mode=cfg_el.get("Mode", ""),
                description=cfg_el.get("Description", ""),
                type=cfg_el.get("Type", ""),
                display=cfg_el.get("Display", ""),
                required=_attr_bool(cfg_el.get("Required")),
                mask=_attr_bool(cfg_el.get("Mask")),
                value=(cfg_el.text or "").strip(),
            )
        )
    return t


def write_template(template: Template, path: str | Path) -> None:
    root = ET.Element("Container", version=template.version)
    ET.SubElement(root, "Name").text = template.name
    ET.SubElement(root, "Repository").text = template.repository
    if template.registry:
        ET.SubElement(root, "Registry").text = template.registry
    ET.SubElement(root, "Network").text = template.network or "bridge"
    if template.webui:
        ET.SubElement(root, "WebUI").text = template.webui
    if template.icon:
        ET.SubElement(root, "Icon").text = template.icon
    ET.SubElement(root, "Shell").text = template.shell or "sh"
    ET.SubElement(root, "Privileged").text = "true" if template.privileged else "false"
    if template.extra_params:
        ET.SubElement(root, "ExtraParams").text = template.extra_params
    if template.post_args:
        ET.SubElement(root, "PostArgs").text = template.post_args
    if template.overview:
        ET.SubElement(root, "Overview").text = template.overview

    for cfg in template.configs:
        elem = ET.SubElement(root, "Config")
        elem.set("Name", cfg.name)
        elem.set("Target", cfg.target)
        if cfg.default:
            elem.set("Default", cfg.default)
        if cfg.mode:
            elem.set("Mode", cfg.mode)
        if cfg.description:
            elem.set("Description", cfg.description)
        elem.set("Type", cfg.type)
        if cfg.display:
            elem.set("Display", cfg.display)
        _set_bool_attr(elem, "Required", cfg.required)
        _set_bool_attr(elem, "Mask", cfg.mask)
        if cfg.value:
            elem.text = cfg.value

    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tree = ET.ElementTree(root)
    ET.indent(tree, space="  ")
    header = b'<?xml version="1.0"?>\n'
    body = ET.tostring(root, encoding="utf-8")
    out_path.write_bytes(header + body)
    out_path.chmod(0o600)
