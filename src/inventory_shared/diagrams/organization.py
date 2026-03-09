# inventory_shared/diagrams/organization.py
"""
Organization diagram generators for PlantUML and Mermaid.
"""

from cartocloud.builders.plantuml import DiagramBuilder, DiagramRenderer, DEPENDENCY
from cartocloud.builders.plantuml.stdlib.awslib20 import (
    Organizations, OrganizationsAccount, OrganizationsManagementAccount,
)

from ..models import AWSOrganization


def generate_organization_plantuml(org: AWSOrganization) -> str:
    """Generate PlantUML organization hierarchy diagram using DiagramBuilder.

    Shows the master account and all tenant accounts in a tree structure.
    If a master account exists, explicit links are drawn from master to each tenant.

    Args:
        org: AWSOrganization with master and tenant accounts

    Returns:
        PlantUML diagram string
    """
    builder = DiagramBuilder(title=f"Organization Hierarchy - {org.id}")

    # Create organization container
    org_safe_id = _safe_id(org.id)
    org_container = Organizations(
        alias=f"org_{org_safe_id}",
        label=f"Organization\\n{org.id}"
    )

    master_account = None

    # Add master account
    if org.master_account_id:
        master = _find_account_by_id(org, org.master_account_id)
        master_alias = f"master_{org_safe_id}"
        master_label = f"Master Account\\n{master.name if master else org.master_account_id}"
        master_account = OrganizationsManagementAccount(
            alias=master_alias,
            label=master_label
        )
        org_container.add_child(master_account)

    # Track tenant accounts for linking
    tenant_accounts = []

    # Add tenant accounts
    for account in org.accounts:
        if not account.is_master and account.status == "ACTIVE":
            account_safe_id = _safe_id(account.id)
            account_label = f"{account.name}\\n{account.id}"
            tenant_account = OrganizationsAccount(
                alias=f"tenant_{account_safe_id}",
                label=account_label
            )
            org_container.add_child(tenant_account)
            tenant_accounts.append(tenant_account)

    builder.add(org_container)

    # Add explicit links from master to each tenant
    if master_account:
        for tenant in tenant_accounts:
            builder.link(master_account, tenant, DEPENDENCY)

    renderer = DiagramRenderer()
    return renderer.render(builder.build())


def generate_organization_mermaid(org: AWSOrganization) -> str:
    """Generate Mermaid organization hierarchy diagram.

    Shows the master account and all tenant accounts in a tree structure.

    Args:
        org: AWSOrganization with master and tenant accounts

    Returns:
        Mermaid diagram string
    """
    lines = ["graph TD"]

    org_safe_id = _safe_id(org.id)
    lines.append(f'    {org_safe_id}["Organization: {org.id}"]')

    # Master account
    master_id = None
    if org.master_account_id:
        master = _find_account_by_id(org, org.master_account_id)
        master_safe_id = _safe_id(org.master_account_id)
        master_name = master.name if master else org.master_account_id
        lines.append(f'    {master_safe_id}["Master: {master_name}"]')
        lines.append(f'    {org_safe_id} --> {master_safe_id}')
        master_id = master_safe_id

    # Tenant accounts
    for account in org.accounts:
        if not account.is_master and account.status == "ACTIVE":
            account_safe_id = _safe_id(account.id)
            lines.append(f'    {account_safe_id}["Tenant: {account.name}"]')

            if master_id:
                lines.append(f'    {master_id} --> {account_safe_id}')
            else:
                lines.append(f'    {org_safe_id} --> {account_safe_id}')

    return "\n".join(lines) + "\n"


def _find_account_by_id(org: AWSOrganization, account_id: str):
    """Find account in organization by ID."""
    for account in org.accounts:
        if account.id == account_id:
            return account
    return None


def _safe_id(identifier: str) -> str:
    """Convert identifier to safe PlantUML/Mermaid ID."""
    return identifier.replace('-', '_').replace('/', '_')
