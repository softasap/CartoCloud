#!/usr/bin/env python3
"""
Script to scan all AWS resources in the account-data folder and generate a comprehensive report.
"""

import json
from pathlib import Path
from collections import defaultdict

def get_all_organizations():
    """Get all organization folders under account-data."""
    account_data_path = Path("account-data")
    if not account_data_path.exists():
        return []
    # Get all first-level folders under account-data
    organizations = [d for d in account_data_path.iterdir() if d.is_dir()]
    return sorted(organizations)

def get_all_json_files(organization):
    """Get all JSON files in the specified organization directory."""
    base_path = Path(f"account-data/{organization}")
    if not base_path.exists():
        return []
    json_files = list(base_path.rglob("*.json"))
    return json_files

def parse_resource_type_from_filename(filename):
    """Parse the AWS resource type from the filename."""
    # Remove region prefix and .json extension
    parts = filename.replace(".json", "").split("-")
    if len(parts) >= 2:
        service = parts[0]
        resource = "-".join(parts[1:])
        return f"{service}.{resource}"
    return filename.replace(".json", "")

def parse_region_from_path(path, organization):
    """Parse the AWS region from the file path."""
    parts = path.parts
    for i, part in enumerate(parts):
        if part == organization and i + 1 < len(parts):
            return parts[i + 1]
    return "unknown"

def load_json_file(filepath):
    """Load and parse a JSON file."""
    try:
        with open(filepath, 'r') as f:
            return json.load(f)
    except Exception as e:
        print(f"Error loading {filepath}: {e}")
        return None

def extract_resource_details(data, resource_type, region):
    """Extract resource details from JSON data."""
    resources = []

    if not data:
        return resources

    # Special handling for ECS clusters (ARNs in clusterArns array)
    if resource_type == "ecs.list-clusters":
        if 'clusterArns' in data:
            for cluster_arn in data['clusterArns']:
                # Extract cluster name from ARN: arn:aws:ecs:region:account:cluster/cluster-name
                cluster_name = cluster_arn.split('/')[-1] if '/' in cluster_arn else cluster_arn

                resource = {
                    'type': resource_type,
                    'region': region,
                    'id': cluster_name,
                    'arn': cluster_arn,
                    'name': cluster_name,
                    'details': {'clusterArn': cluster_arn, 'clusterName': cluster_name}
                }
                resources.append(resource)
        return resources

    # Special handling for EC2 instances (nested in Reservations)
    if resource_type == "ec2.describe-instances":
        if 'Reservations' in data:
            for reservation in data['Reservations']:
                if 'Instances' in reservation:
                    for instance in reservation['Instances']:
                        # Extract instance name from tags
                        instance_name = 'unnamed'
                        if 'Tags' in instance:
                            for tag in instance['Tags']:
                                if tag.get('Key') == 'Name':
                                    instance_name = tag.get('Value', 'unnamed')
                                    break

                        # Extract public IP
                        public_ip = instance.get('PublicIpAddress', '')
                        if not public_ip and 'NetworkInterfaces' in instance:
                            for ni in instance['NetworkInterfaces']:
                                if 'Association' in ni and 'PublicIp' in ni['Association']:
                                    public_ip = ni['Association']['PublicIp']
                                    break

                        resource = {
                            'type': resource_type,
                            'region': region,
                            'id': instance.get('InstanceId', 'unknown'),
                            'name': instance_name,
                            'public_ip': public_ip,
                            'private_ip': instance.get('PrivateIpAddress', ''),
                            'state': instance.get('State', {}).get('Name', 'unknown'),
                            'instance_type': instance.get('InstanceType', ''),
                            'details': instance
                        }
                        resources.append(resource)
        return resources

    # Common patterns for resource lists
    resource_keys = [
        'Vpcs', 'Subnets', 'SecurityGroups', 'Instances', 'Reservations',
        'InternetGateways', 'RouteTables', 'NetworkAcls', 'Volumes', 'Snapshots',
        'Addresses', 'NetworkInterfaces', 'VpcPeeringConnections', 'VpnConnections',
        'VpnGateways', 'VpcEndpoints', 'VpcEndpointConnections', 'FlowLogs',
        'AvailabilityZones', 'Images',
        'DBInstances', 'DBSnapshots',
        'Functions', 'Layers',
        'clusterArns', 'clusters',
        'TableNames',
        'Keys',
        'Topics',
        'Queues',
        'trailList',
        'CompositeAlarms', 'MetricAlarms',
        'Analyzers',
        'Items', 'RestApis',
        'AutoScalingGroups', 'Policies',
        'Stacks',
        'Connections',
        'Repositories',
        'FileSystemDescriptions',
        'CacheClusters',
        'Applications',
        'LoadBalancers', 'LoadBalancerPolicies',
        'DomainNames',
        'EventBus', 'Rules',
        'DeliveryStreams',
        'VaultList',
        'Jobs', 'Triggers',
        'Detectors',
        'Instances', 'LoadBalancers',  # Lightsail
        'Destinations', 'LogGroups', 'ResourcePolicies',
        'ClusterSubnetGroups', 'Clusters',  # Redshift
        'SecretList',
        'ConfigRules', 'ConfigurationRecorders', 'DeliveryChannels',
        'Detectors',  # GuardDuty
        'Buckets',  # S3
    ]

    for key in resource_keys:
        if key in data:
            items = data[key]
            if isinstance(items, list):
                # Always process the resource type, even if empty
                for item in items:
                    resource = {
                        'type': resource_type,
                        'region': region,
                        'details': item
                    }
                    # Try to extract common identifiers
                    if 'VpcId' in item:
                        resource['id'] = item['VpcId']
                    elif 'SubnetId' in item:
                        resource['id'] = item['SubnetId']
                    elif 'GroupId' in item:
                        resource['id'] = item['GroupId']
                    elif 'InstanceId' in item:
                        resource['id'] = item['InstanceId']
                    elif 'InternetGatewayId' in item:
                        resource['id'] = item['InternetGatewayId']
                    elif 'RouteTableId' in item:
                        resource['id'] = item['RouteTableId']
                    elif 'NetworkAclId' in item:
                        resource['id'] = item['NetworkAclId']
                    elif 'VolumeId' in item:
                        resource['id'] = item['VolumeId']
                    elif 'SnapshotId' in item:
                        resource['id'] = item['SnapshotId']
                    elif 'PublicIp' in item:
                        resource['id'] = item['PublicIp']
                    elif 'DBInstanceIdentifier' in item:
                        resource['id'] = item['DBInstanceIdentifier']
                    elif 'FunctionName' in item:
                        resource['id'] = item['FunctionName']
                    elif 'DBSnapshotIdentifier' in item:
                        resource['id'] = item['DBSnapshotIdentifier']
                    elif 'KeyId' in item:
                        resource['id'] = item['KeyId']
                    elif 'TopicArn' in item:
                        resource['id'] = item['TopicArn']
                    elif 'QueueUrl' in item:
                        resource['id'] = item['QueueUrl']
                    elif 'TrailARN' in item:
                        resource['id'] = item['TrailARN']
                    elif 'AlarmName' in item:
                        resource['id'] = item['AlarmName']
                    elif 'AnalyzerArn' in item:
                        resource['id'] = item['AnalyzerArn']
                    elif 'Id' in item:
                        resource['id'] = item['Id']
                    elif 'Name' in item:
                        resource['id'] = item['Name']
                    elif 'Arn' in item:
                        resource['id'] = item['Arn']
                    elif 'RepositoryName' in item:
                        resource['id'] = item['RepositoryName']
                    elif 'FileSystemId' in item:
                        resource['id'] = item['FileSystemId']
                    elif 'CacheClusterId' in item:
                        resource['id'] = item['CacheClusterId']
                    elif 'ApplicationName' in item:
                        resource['id'] = item['ApplicationName']
                    elif 'LoadBalancerArn' in item:
                        resource['id'] = item['LoadBalancerArn']
                    elif 'LoadBalancerName' in item:
                        resource['id'] = item['LoadBalancerName']
                    elif 'DomainName' in item:
                        resource['id'] = item['DomainName']
                    elif 'RuleName' in item:
                        resource['id'] = item['RuleName']
                    elif 'DeliveryStreamName' in item:
                        resource['id'] = item['DeliveryStreamName']
                    elif 'VaultARN' in item:
                        resource['id'] = item['VaultARN']
                    elif 'JobName' in item:
                        resource['id'] = item['JobName']
                    elif 'TriggerName' in item:
                        resource['id'] = item['TriggerName']
                    elif 'DetectorId' in item:
                        resource['id'] = item['DetectorId']
                    elif 'ClusterIdentifier' in item:
                        resource['id'] = item['ClusterIdentifier']
                    elif 'SecretId' in item:
                        resource['id'] = item['SecretId']
                    elif 'RecorderName' in item:
                        resource['id'] = item['RecorderName']
                    elif 'ChannelName' in item:
                        resource['id'] = item['ChannelName']
                    elif 'RegionName' in item:
                        resource['id'] = item['RegionName']
                    else:
                        resource['id'] = 'unknown'

                    resources.append(resource)

    return resources

def scan_all_resources(organization):
    """Scan all resources in the specified organization folder."""
    json_files = get_all_json_files(organization)

    resources_by_type = defaultdict(list)
    resources_by_region = defaultdict(list)

    for filepath in json_files:
        # Skip describe-regions.json as it's not a resource
        if "describe-regions.json" in str(filepath):
            continue

        region = parse_region_from_path(filepath, organization)
        resource_type = parse_resource_type_from_filename(filepath.name)

        data = load_json_file(filepath)
        if data:
            resources = extract_resource_details(data, resource_type, region)
            # Always ensure resource type is in the dictionary, even if empty
            if resource_type not in resources_by_type:
                resources_by_type[resource_type] = []
            for resource in resources:
                resources_by_type[resource['type']].append(resource)
                resources_by_region[region].append(resource)

    return resources_by_type, resources_by_region

def generate_markdown_report(resources_by_type, resources_by_region, organization):
    """Generate a markdown report of all resources."""
    lines = []

    org_display = organization.upper()
    lines.append(f"# {org_display} AWS Resources Report")
    lines.append("")
    lines.append(f"This document provides a comprehensive overview of all AWS resources in the {org_display} account.")
    lines.append("")
    lines.append("---")
    lines.append("")

    # Summary
    total_resources = sum(len(resources) for resources in resources_by_type.values())
    total_types = len(resources_by_type)
    total_regions = len(resources_by_region)

    lines.append("## Summary")
    lines.append("")
    lines.append(f"- **Total Resources**: {total_resources}")
    lines.append(f"- **Resource Types**: {total_types}")
    lines.append(f"- **Regions**: {total_regions}")
    lines.append("")

    # Resources by Type
    lines.append("## Resources by Type")
    lines.append("")

    # Sort resource types alphabetically
    sorted_types = sorted(resources_by_type.keys())

    for resource_type in sorted_types:
        resources = resources_by_type[resource_type]
        lines.append(f"### {resource_type}")
        lines.append("")
        lines.append(f"**Count**: {len(resources)}")
        lines.append("")

        if resources:
            # Special handling for EC2 instances
            if resource_type == "ec2.describe-instances":
                lines.append("| Instance ID | Name | Public IP | Private IP | State | Type | Region |")
                lines.append("|-------------|------|-----------|------------|-------|------|--------|")

                for resource in resources:
                    instance_id = resource.get('id', 'unknown')
                    name = resource.get('name', 'unnamed')
                    public_ip = resource.get('public_ip', '-')
                    private_ip = resource.get('private_ip', '-')
                    state = resource.get('state', 'unknown')
                    instance_type = resource.get('instance_type', '')
                    region = resource['region']

                    lines.append(f"| {instance_id} | {name} | {public_ip} | {private_ip} | {state} | {instance_type} | {region} |")
            else:
                lines.append("| ID | Region | Key Details |")
                lines.append("|----|--------|-------------|")

                for resource in resources:
                    details = resource['details']

                    # Extract some key details
                    detail_parts = []
                    if 'CidrBlock' in details:
                        detail_parts.append(f"CIDR: {details['CidrBlock']}")
                    if 'State' in details:
                        detail_parts.append(f"State: {details['State']}")
                    if 'IsDefault' in details:
                        detail_parts.append(f"Default: {details['IsDefault']}")
                    if 'OwnerId' in details:
                        detail_parts.append(f"Owner: {details['OwnerId']}")
                    if 'AvailabilityZone' in details:
                        detail_parts.append(f"AZ: {details['AvailabilityZone']}")
                    if 'Description' in details:
                        detail_parts.append(f"Desc: {details['Description'][:50]}")
                    if 'InstanceTenancy' in details:
                        detail_parts.append(f"Tenancy: {details['InstanceTenancy']}")

                    details_str = ", ".join(detail_parts) if detail_parts else "-"

                    lines.append(f"| {resource['id']} | {resource['region']} | {details_str} |")
        else:
            # Empty resource types - show no message, just empty table
            pass

    # Resources by Region
    lines.append("---")
    lines.append("")
    lines.append("## Resources by Region")
    lines.append("")

    # Sort regions alphabetically
    sorted_regions = sorted(resources_by_region.keys())

    for region in sorted_regions:
        resources = resources_by_region[region]

        # Group by type in this region
        resources_by_type_in_region = defaultdict(list)
        for resource in resources:
            resources_by_type_in_region[resource['type']].append(resource)

        lines.append(f"### {region}")
        lines.append("")
        lines.append(f"**Total Resources**: {len(resources)}")
        lines.append("")

        # Sort resource types in this region
        sorted_types_in_region = sorted(resources_by_type_in_region.keys())

        for resource_type in sorted_types_in_region:
            type_resources = resources_by_type_in_region[resource_type]
            lines.append(f"- **{resource_type}**: {len(type_resources)}")

        lines.append("")

    return "\n".join(lines)

def main():
    """Main function."""
    # Get all organizations
    organizations = get_all_organizations()

    if not organizations:
        print("No organization folders found under account-data/")
        return

    print(f"Found {len(organizations)} organization(s): {[org.name for org in organizations]}")
    print("")

    total_resources_all = 0

    for org_path in organizations:
        organization = org_path.name
        print(f"--- Scanning {organization} ---")

        resources_by_type, resources_by_region = scan_all_resources(organization)
        resource_count = sum(len(r) for r in resources_by_type.values())
        total_resources_all += resource_count

        print(f"Found {resource_count} resources across {len(resources_by_type)} types and {len(resources_by_region)} regions")

        print("Generating report...")
        report = generate_markdown_report(resources_by_type, resources_by_region, organization)

        # Write report to file with uppercase organization name
        report_filename = f"{organization.upper()}.md"
        with open(report_filename, "w") as f:
            f.write(report)

        print(f"Report generated: {report_filename}")
        print("")

    print(f"--- Summary ---")
    print(f"Total resources across all organizations: {total_resources_all}")

if __name__ == "__main__":
    main()
