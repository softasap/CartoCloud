# tests/inventory_shared/test_plantuml_builder.py
"""
Tests for PlantUML builder-based diagram generators.

Validates that the builder API produces correct PlantUML output
with proper includes, container syntax, and closing braces on separate lines.
"""

import pytest

from src.inventory_shared.models import AccountData, VPC, EC2Instance, SecurityGroup, ECSCluster, EKSCluster
from src.inventory_shared.plantuml_builder import (
    generate_instance_plantuml,
    generate_ecs_plantuml,
    generate_eks_plantuml,
)


class TestInstancePlantUML:
    """Tests for EC2 instance PlantUML generator using builder API."""

    def test_generate_with_vpc_and_instances(self):
        """Should generate valid PlantUML with VPC container and EC2 instances."""
        account_data = AccountData(
            account_name='test',
            account_id='123456789012',
            vpcs={
                'vpc-12345678': VPC(
                    vpc_id='vpc-12345678',
                    cidr_block='172.31.0.0/16',
                    name='Test VPC',
                )
            },
            instances={
                'i-12345678': EC2Instance(
                    instance_id='i-12345678',
                    instance_type='t3.micro',
                    state='running',
                    vpc_id='vpc-12345678',
                    subnet_id='subnet-12345678',
                    tags={'Name': 'Test Instance'},
                ),
                'i-no-subnet': EC2Instance(
                    instance_id='i-no-subnet',
                    instance_type='t2.small',
                    state='stopped',
                    vpc_id='vpc-12345678',
                    subnet_id='',  # Empty subnet for edge case testing
                ),
            },
            security_groups={},
        )

        puml = generate_instance_plantuml(account_data, 'vpc-12345678')

        # Verify basic structure
        assert '@startuml' in puml
        assert '@enduml' in puml
        assert 'title EC2 Instances in VPC' in puml

        # Verify includes are present (no .puml extension)
        assert '!include <awslib20/AWSCommon>' in puml
        assert '!include <awslib20/Groups/VPC>' in puml
        assert '!include <awslib20/Compute/EC2>' in puml

        # Verify VPC container syntax
        assert 'VPCGroup(vpc_12345678, "VPC: Test VPC (172.31.0.0/16)") {' in puml

        # Verify EC2 instance is rendered (4th param for descr is empty string)
        assert 'EC2(i_12345678, "Test Instance", "t3.micro", "")' in puml

        # Verify VPC closing brace comes before @enduml
        assert '}\n\n@enduml' in puml

    def test_generate_with_security_groups(self):
        """Should include security groups with proper empty container format."""
        account_data = AccountData(
            account_name='test',
            account_id='123456789012',
            vpcs={
                'vpc-12345678': VPC(
                    vpc_id='vpc-12345678',
                    cidr_block='172.31.0.0/16',
                    name='Test VPC',
                )
            },
            instances={},
            security_groups={
                'sg-12345678': SecurityGroup(
                    group_id='sg-12345678',
                    group_name='test-sg',
                    vpc_id='vpc-12345678',
                    description='Test security group',
                )
            },
        )

        puml = generate_instance_plantuml(account_data, 'vpc-12345678')

        # Verify security group is rendered
        assert 'SecurityGroupGroup(sg_12345678, "SecurityGroup: test-sg")' in puml

        # Verify empty container format: opening brace on header line, closing on separate line
        # Pattern: SecurityGroupGroup(...) {\n  }
        assert 'SecurityGroupGroup(sg_12345678, "SecurityGroup: test-sg") {\n  }' in puml

    def test_closing_braces_on_separate_lines(self):
        """PlantUML requirement: closing braces must be on separate lines."""
        account_data = AccountData(
            account_name='test',
            account_id='123456789012',
            vpcs={
                'vpc-12345678': VPC(
                    vpc_id='vpc-12345678',
                    cidr_block='172.31.0.0/16',
                    name='Test VPC',
                )
            },
            instances={
                'i-12345678': EC2Instance(
                    instance_id='i-12345678',
                    instance_type='t3.micro',
                    state='running',
                    vpc_id='vpc-12345678',
                    subnet_id='subnet-12345678',
                )
            },
            security_groups={
                'sg-12345678': SecurityGroup(
                    group_id='sg-12345678',
                    group_name='test-sg',
                    vpc_id='vpc-12345678',
                    description='Test',
                )
            },
        )

        puml = generate_instance_plantuml(account_data, 'vpc-12345678')

        # Check that empty SecurityGroupGroup has proper format
        # Should be: "  SecurityGroupGroup(...) {\n  }" NOT "  SecurityGroupGroup(...) {}"
        assert 'SecurityGroupGroup(sg_12345678, "SecurityGroup: test-sg") {\n  }' in puml
        # Should NOT have closing brace on same line
        assert 'SecurityGroupGroup(sg_12345678, "SecurityGroup: test-sg") {}' not in puml


class TestECSPlantUML:
    """Tests for ECS PlantUML generator using builder API."""

    def test_generate_ecs_cluster(self):
        """Should generate valid PlantUML for ECS cluster."""
        account_data = AccountData(
            account_name='test',
            account_id='123456789012',
            vpcs={},
            instances={},
            security_groups={},
            ecs_clusters={
                'test-cluster': ECSCluster(
                    cluster_arn='arn:aws:ecs:us-east-1:123456789012:cluster/test-cluster',
                    cluster_name='test-cluster',
                    status='ACTIVE',
                    vpc_id='vpc-12345678',
                )
            },
        )

        puml = generate_ecs_plantuml(account_data, 'test-cluster')

        # Verify basic structure
        assert '@startuml' in puml
        assert '@enduml' in puml
        assert 'title ECS Cluster: test-cluster' in puml

        # Verify includes
        assert '!include <awslib20/Containers/ElasticContainerService>' in puml

        # Verify ECS cluster is rendered (4th param for descr is empty string)
        assert 'ElasticContainerService(test_cluster, "test-cluster", "ACTIVE", "")' in puml

    def test_generate_ecs_cluster_placeholder(self):
        """Should generate placeholder when cluster not found."""
        account_data = AccountData(
            account_name='test',
            account_id='123456789012',
            vpcs={},
            instances={},
            security_groups={},
            ecs_clusters={},
        )

        puml = generate_ecs_plantuml(account_data, 'missing-cluster')

        assert 'placeholder' in puml
        assert 'No cluster data found' in puml


class TestEKSPlantUML:
    """Tests for EKS PlantUML generator using builder API."""

    def test_generate_eks_cluster(self):
        """Should generate valid PlantUML for EKS cluster."""
        account_data = AccountData(
            account_name='test',
            account_id='123456789012',
            vpcs={
                'vpc-12345678': VPC(
                    vpc_id='vpc-12345678',
                    cidr_block='172.31.0.0/16',
                    name='Test VPC',
                )
            },
            instances={},
            security_groups={},
            eks_clusters={
                'test-cluster': EKSCluster(
                    name='test-cluster',
                    arn='arn:aws:eks:us-east-1:123456789012:cluster/test-cluster',
                    version='1.28',
                    endpoint='https://example.com',
                    vpc_ids=['vpc-12345678'],
                )
            },
        )

        puml = generate_eks_plantuml(account_data, 'test-cluster')

        # Verify basic structure
        assert '@startuml' in puml
        assert '@enduml' in puml
        assert 'title EKS Cluster: test-cluster' in puml

        # Verify includes
        assert '!include <awslib20/Containers/ElasticKubernetesService>' in puml

        # Verify EKS cluster is rendered with VPC as child (4th param for descr is empty string)
        assert 'ElasticKubernetesService(test_cluster, "test-cluster", "1.28", "")' in puml
        assert 'VPCGroup(vpc_12345678, "VPC: Test VPC (172.31.0.0/16)")' in puml

    def test_generate_eks_cluster_placeholder(self):
        """Should generate placeholder when cluster not found."""
        account_data = AccountData(
            account_name='test',
            account_id='123456789012',
            vpcs={},
            instances={},
            security_groups={},
            eks_clusters={},
        )

        puml = generate_eks_plantuml(account_data, 'missing-cluster')

        assert 'placeholder' in puml
        assert 'No cluster data found' in puml


class TestSafeIdGeneration:
    """Tests for safe identifier generation."""

    def test_hyphens_converted_to_underscores(self):
        """AWS IDs with hyphens should have them converted to underscores."""
        account_data = AccountData(
            account_name='test',
            account_id='123456789012',
            vpcs={
                'vpc-abc-123-def': VPC(
                    vpc_id='vpc-abc-123-def',
                    cidr_block='172.31.0.0/16',
                    name='Test VPC',
                )
            },
            instances={
                'i-abc-123-def': EC2Instance(
                    instance_id='i-abc-123-def',
                    instance_type='t3.micro',
                    state='running',
                    vpc_id='vpc-abc-123-def',
                    subnet_id='subnet-abc-123',
                )
            },
            security_groups={
                'sg-xyz-789-uvw': SecurityGroup(
                    group_id='sg-xyz-789-uvw',
                    group_name='test-sg',
                    vpc_id='vpc-abc-123-def',
                    description='Test',
                )
            },
        )

        puml = generate_instance_plantuml(account_data, 'vpc-abc-123-def')

        # Verify hyphens are replaced with underscores in PlantUML aliases
        assert 'VPCGroup(vpc_abc_123_def,' in puml
        assert 'EC2(i_abc_123_def,' in puml
        assert 'SecurityGroupGroup(sg_xyz_789_uvw,' in puml
