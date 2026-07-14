# inventory_shared/diagrams/highlevel_4p1.py
"""
High-level 4+1 deployment-view diagram generators (PlantUML + Mermaid).

Renders a clean, uncluttered per-Environment architecture picture showing only
the top-level objects (VPC, Internet Gateway, Load Balancer, Auto Scaling Group
+ member EC2, standalone EC2, RDS Database) and their relationships.

Consumes the UNIFIED cloud models (VPC, InternetGateway, AWSLoadBalancer,
AutoScalingGroup, EC2Instance, RDSDatabase) aggregated by EnvironmentOverview.
Uses raw deployment shapes (cloud/node/database/rectangle) — NOT the awslib20
sprite library — to keep the picture lightweight and dependency-free.
"""

from __future__ import annotations

import re
from typing import List

from ..models import EC2Instance, EnvironmentOverview


def _sanitize(text: str | None) -> str:
    """Strip chars that break PlantUML/Mermaid labels (``[](){}|`` + newlines)."""
    if not text:
        return ""
    cleaned = re.sub(r"[\[\](){}|]", "", str(text))
    return cleaned.replace("\n", " ").strip()


def _ec2_name(ec2: EC2Instance) -> str:
    """Display name for an EC2 instance (Name tag, if present)."""
    return ec2.tags.get("Name", "") if ec2.tags else ""


def _alias(base: str, index: int, used: set[str]) -> str:
    """Return a unique PlantUML alias / Mermaid node id."""
    candidate = f"{base}_{index}"
    while candidate in used:
        index += 1
        candidate = f"{base}_{index}"
    used.add(candidate)
    return candidate


def _puml_join(*parts: str) -> str:
    """Join non-empty label parts with a PlantUML newline (\\n)."""
    return "\\n".join(p for p in parts if p)


def _mmd_join(*parts: str) -> str:
    """Join non-empty label parts with a Mermaid <br/>."""
    return "<br/>".join(p for p in parts if p)


# -----------------------------------------------------------------------------
# PlantUML (primary)
# -----------------------------------------------------------------------------

def generate_highlevel_plantuml(view: EnvironmentOverview) -> str:
    """Generate the PlantUML deployment diagram for one environment."""
    used: set[str] = set()
    nodes: List[str] = []
    edges: List[str] = []

    inet = _alias("inet", 0, used)
    nodes.append(f'cloud "Internet" as {inet}')

    igw = _puml_internet_gateways(view, used, nodes, edges, inet)
    lb = _puml_load_balancers(view, used, nodes, edges, igw)
    _puml_autoscaling_groups(view, used, nodes, edges, lb)
    _puml_standalone_instances(view, used, nodes, edges, lb)
    _puml_databases(view, used, nodes)

    return _wrap_plantuml(view, nodes, edges)


def _puml_internet_gateways(view, used, nodes, edges, inet) -> List[str]:
    """Emit Internet Gateway nodes; return their aliases."""
    aliases: List[str] = []
    for idx, igw in enumerate(view.internet_gateways):
        alias = _alias("igw", idx, used)
        aliases.append(alias)
        nodes.append(f'  node "Internet Gateway\\n{_sanitize(igw.igw_id)}" as {alias}')
        edges.append(f"{inet} --> {alias} : HTTPS")
    return aliases


def _puml_load_balancers(view, used, nodes, edges, igw_aliases) -> List[str]:
    """Emit Load Balancer nodes wired from the first IGW; return aliases."""
    aliases: List[str] = []
    for idx, lb in enumerate(view.load_balancers):
        alias = _alias("lb", idx, used)
        aliases.append(alias)
        label = _puml_join("Load Balancer", _sanitize(lb.name), _sanitize(lb.dns_name))
        nodes.append(f'  node "{label}" as {alias}')
        if igw_aliases:
            edges.append(f"{igw_aliases[0]} --> {alias} : routes")
    return aliases


def _puml_autoscaling_groups(view, used, nodes, edges, lb_aliases) -> None:
    """Emit ASG containers with their member EC2 instances."""
    for idx, asg in enumerate(view.autoscaling_groups):
        asg_alias = _alias("asg", idx, used)
        nodes.append(f'  rectangle "Auto Scaling Group\\n{_sanitize(asg.name)}" as {asg_alias} {{')
        for j, member in enumerate(asg.members):
            ec2 = _alias("ec2", j, used)
            label = _puml_join("EC2", _sanitize(member.instance_id), _sanitize(_ec2_name(member)))
            nodes.append(f'    node "{label}" as {ec2}')
            edges.append(f"{asg_alias} *-- {ec2} : contains")
        nodes.append("  }")
        if lb_aliases:
            edges.append(f"{lb_aliases[idx % len(lb_aliases)]} --> {asg_alias} : forwards")


def _puml_standalone_instances(view, used, nodes, edges, lb_aliases) -> None:
    """Emit standalone (non-ASG) EC2 instances."""
    for idx, ec in enumerate(view.standalone_instances):
        ec2 = _alias("ec2s", idx, used)
        label = _puml_join("EC2", _sanitize(ec.instance_id), _sanitize(_ec2_name(ec)))
        nodes.append(f'  node "{label}" as {ec2}')
        if lb_aliases:
            edges.append(f"{lb_aliases[0]} --> {ec2} : forwards")


def _puml_databases(view, used, nodes) -> None:
    """Emit RDS database nodes."""
    for idx, db in enumerate(view.databases):
        alias = _alias("rds", idx, used)
        label = _puml_join("RDS", _sanitize(db.db_instance_id), _sanitize(db.endpoint))
        nodes.append(f'  database "{label}" as {alias}')


def _wrap_plantuml(view, nodes: List[str], edges: List[str]) -> str:
    """Wrap node/edge lists with the @startuml header, VPC container, legend."""
    out: List[str] = ["@startuml", _puml_skinparam()]
    out.append(f"title High-level 4+1 view - {_sanitize(view.environment)}")
    out.append("")
    if view.vpc is not None:
        vpc_label = _puml_join("VPC", _sanitize(view.vpc.vpc_id), _sanitize(view.vpc.cidr_block))
        out.append(f'rectangle "{vpc_label}" as vpc_0 <<VPC>> {{')
        out.extend(nodes)
        out.append("}")
    else:
        out.append(f"' no tagged VPC for environment {_sanitize(view.environment)}")
        out.extend(nodes)
    out.extend(edges)
    out.append(_puml_legend())
    out.append("@enduml")
    return "\n".join(out) + "\n"


def _puml_skinparam() -> str:
    """Clean skinparam block."""
    return (
        "skinparam shadowing false\nskinparam roundCorner 12\n"
        "skinparam ArrowColor #555555\nskinparam NodeBackgroundColor #FFFFFF\n"
        "skinparam NodeBorderColor #8C4FFF\nskinparam CloudBackgroundColor #F2F7FF\n"
        "skinparam CloudBorderColor #2F6FBF\nskinparam DatabaseBackgroundColor #FFFFFF\n"
        "skinparam DatabaseBorderColor #2E7D32\nhide empty members\nleft to right direction"
    )


def _puml_legend() -> str:
    """Shape legend."""
    return (
        "legend bottom right\n"
        "  |= Shape |= Meaning |\n  | cloud | External network |\n"
        "  | rectangle | VPC / ASG container |\n  | node | Compute / LB / IGW |\n"
        "  | database | RDS |\nendlegend"
    )


# -----------------------------------------------------------------------------
# Mermaid (mirror)
# -----------------------------------------------------------------------------

def generate_highlevel_mermaid(view: EnvironmentOverview) -> str:
    """Generate the Mermaid flowchart mirror for one environment."""
    used: set[str] = set()
    nodes: List[str] = []
    edges: List[str] = []

    inet = _alias("inet", 0, used)
    nodes.append(f"  {inet}(((Internet)))")

    igw = _mmd_internet_gateways(view, used, nodes, edges, inet)
    lb = _mmd_load_balancers(view, used, nodes, edges, igw)
    _mmd_autoscaling_groups(view, used, nodes, edges, lb)
    _mmd_standalone_instances(view, used, nodes, edges, lb)
    _mmd_databases(view, used, nodes)

    return _wrap_mermaid(view, nodes, edges)


def _mmd_internet_gateways(view, used, nodes, edges, inet) -> List[str]:
    """Emit Internet Gateway nodes; return aliases."""
    aliases: List[str] = []
    for idx, igw in enumerate(view.internet_gateways):
        alias = _alias("igw", idx, used)
        aliases.append(alias)
        nodes.append(f'  {alias}["Internet Gateway<br/>{_sanitize(igw.igw_id)}"]')
        edges.append(f"  {inet} -- HTTPS --> {alias}")
    return aliases


def _mmd_load_balancers(view, used, nodes, edges, igw_aliases) -> List[str]:
    """Emit Load Balancer nodes; return aliases."""
    aliases: List[str] = []
    for idx, lb in enumerate(view.load_balancers):
        alias = _alias("lb", idx, used)
        aliases.append(alias)
        label = _mmd_join("Load Balancer", _sanitize(lb.name), _sanitize(lb.dns_name))
        nodes.append(f'  {alias}["{label}"]')
        if igw_aliases:
            edges.append(f"  {igw_aliases[0]} -- routes --> {alias}")
    return aliases


def _mmd_autoscaling_groups(view, used, nodes, edges, lb_aliases) -> None:
    """Emit ASG subgraphs with member EC2 instances."""
    for idx, asg in enumerate(view.autoscaling_groups):
        asg_alias = _alias("asg", idx, used)
        nodes.append(f'  subgraph {asg_alias} ["Auto Scaling Group<br/>{_sanitize(asg.name)}"]')
        for j, member in enumerate(asg.members):
            ec2 = _alias("ec2", j, used)
            label = _mmd_join("EC2", _sanitize(member.instance_id), _sanitize(_ec2_name(member)))
            nodes.append(f'  {ec2}["{label}"]')
            edges.append(f"  {asg_alias} -.- {ec2}")
        nodes.append("  end")
        if lb_aliases:
            edges.append(f"  {lb_aliases[idx % len(lb_aliases)]} -- forwards --> {asg_alias}")


def _mmd_standalone_instances(view, used, nodes, edges, lb_aliases) -> None:
    """Emit standalone (non-ASG) EC2 instances."""
    for idx, ec in enumerate(view.standalone_instances):
        ec2 = _alias("ec2s", idx, used)
        label = _mmd_join("EC2", _sanitize(ec.instance_id), _sanitize(_ec2_name(ec)))
        nodes.append(f'  {ec2}["{label}"]')
        if lb_aliases:
            edges.append(f"  {lb_aliases[0]} -- forwards --> {ec2}")


def _mmd_databases(view, used, nodes) -> None:
    """Emit RDS database cylinder nodes."""
    for idx, db in enumerate(view.databases):
        alias = _alias("rds", idx, used)
        label = _mmd_join("RDS", _sanitize(db.db_instance_id), _sanitize(db.endpoint))
        nodes.append(f'  {alias}[("{label}")]')


def _wrap_mermaid(view, nodes: List[str], edges: List[str]) -> str:
    """Wrap mermaid node/edge lists with the flowchart header and VPC subgraph."""
    out: List[str] = ["flowchart LR", ""]
    if view.vpc is not None:
        vpc_label = _mmd_join("VPC", _sanitize(view.vpc.vpc_id), _sanitize(view.vpc.cidr_block))
        out.append(f'  subgraph vpc_0 ["{vpc_label}"]')
        out.extend(nodes)
        out.append("  end")
    else:
        out.append(f"  %% no tagged VPC for environment {_sanitize(view.environment)}")
        out.extend(nodes)
    out.append("")
    out.extend(edges)
    return "\n".join(out) + "\n"


__all__ = ["generate_highlevel_plantuml", "generate_highlevel_mermaid"]
