import { CfnOutput, Duration, RemovalPolicy, Stack, StackProps } from "aws-cdk-lib";
import * as ec2 from "aws-cdk-lib/aws-ec2";
import * as ecs from "aws-cdk-lib/aws-ecs";
import * as ecr from "aws-cdk-lib/aws-ecr";
import * as iam from "aws-cdk-lib/aws-iam";
import * as rds from "aws-cdk-lib/aws-rds";
import * as secretsmanager from "aws-cdk-lib/aws-secretsmanager";
import * as logs from "aws-cdk-lib/aws-logs";
import * as ecsPatterns from "aws-cdk-lib/aws-ecs-patterns";
import * as cloudfront from "aws-cdk-lib/aws-cloudfront";
import * as origins from "aws-cdk-lib/aws-cloudfront-origins";
import * as wafv2 from "aws-cdk-lib/aws-wafv2";
import { Construct } from "constructs";

export class InvariaStack extends Stack {
  constructor(scope: Construct, id: string, props: StackProps) {
    super(scope, id, props);

    const operatorIp = process.env.INVARIA_OPERATOR_IPV4;
    const sshKeyName = process.env.INVARIA_SSH_KEY_NAME;
    const imageTag = process.env.INVARIA_IMAGE_TAG || "bootstrap";
    if (!operatorIp || !/^\d{1,3}(?:\.\d{1,3}){3}\/32$/.test(operatorIp)) {
      throw new Error("Set INVARIA_OPERATOR_IPV4 to the operator's current IPv4 /32.");
    }
    if (!sshKeyName) throw new Error("Set INVARIA_SSH_KEY_NAME to an existing EC2 key pair.");

    const vpc = new ec2.Vpc(this, "Vpc", {
      maxAzs: 2,
      natGateways: 1,
      subnetConfiguration: [
        { name: "Public", subnetType: ec2.SubnetType.PUBLIC, cidrMask: 24 },
        { name: "App", subnetType: ec2.SubnetType.PRIVATE_WITH_EGRESS, cidrMask: 24 },
        { name: "Data", subnetType: ec2.SubnetType.PRIVATE_ISOLATED, cidrMask: 24 },
      ],
    });
    const apiGroup = new ec2.SecurityGroup(this, "ApiGroup", { vpc });
    const webGroup = new ec2.SecurityGroup(this, "WebGroup", { vpc });
    const dbGroup = new ec2.SecurityGroup(this, "DatabaseGroup", { vpc });
    const tunnelGroup = new ec2.SecurityGroup(this, "TunnelGroup", { vpc });
    const loadBalancerGroup = new ec2.SecurityGroup(this, "LoadBalancerGroup", { vpc });
    dbGroup.addIngressRule(apiGroup, ec2.Port.tcp(5432));
    apiGroup.addIngressRule(webGroup, ec2.Port.tcp(8000));
    tunnelGroup.addIngressRule(apiGroup, ec2.Port.tcp(11434));
    tunnelGroup.addIngressRule(ec2.Peer.ipv4(operatorIp), ec2.Port.tcp(22));
    loadBalancerGroup.addIngressRule(ec2.Peer.prefixList("pl-b8a742d1"), ec2.Port.tcp(80));

    const database = new rds.DatabaseInstance(this, "Database", {
      vpc,
      vpcSubnets: { subnetType: ec2.SubnetType.PRIVATE_ISOLATED },
      securityGroups: [dbGroup],
      engine: rds.DatabaseInstanceEngine.postgres({ version: rds.PostgresEngineVersion.VER_17 }),
      instanceType: ec2.InstanceType.of(ec2.InstanceClass.T4G, ec2.InstanceSize.MICRO),
      databaseName: "invaria",
      credentials: rds.Credentials.fromGeneratedSecret("invaria"),
      allocatedStorage: 20,
      storageEncrypted: true,
      backupRetention: Duration.days(1),
      deletionProtection: false,
      removalPolicy: RemovalPolicy.DESTROY,
      publiclyAccessible: false,
    });
    if (!database.secret) throw new Error("RDS credentials secret was not created");
    const apiToken = new secretsmanager.Secret(this, "ApiToken", {
      generateSecretString: { passwordLength: 48, excludePunctuation: true },
      removalPolicy: RemovalPolicy.DESTROY,
    });
    const apiRepository = new ecr.Repository(this, "ApiRepository", {
      repositoryName: "invaria-api",
      imageScanOnPush: true,
      imageTagMutability: ecr.TagMutability.IMMUTABLE,
      emptyOnDelete: true,
      removalPolicy: RemovalPolicy.DESTROY,
    });
    const webRepository = new ecr.Repository(this, "WebRepository", {
      repositoryName: "invaria-web",
      imageScanOnPush: true,
      imageTagMutability: ecr.TagMutability.IMMUTABLE,
      emptyOnDelete: true,
      removalPolicy: RemovalPolicy.DESTROY,
    });

    const tunnel = new ec2.Instance(this, "LaptopTunnel", {
      vpc,
      vpcSubnets: { subnetType: ec2.SubnetType.PUBLIC },
      instanceType: ec2.InstanceType.of(ec2.InstanceClass.T4G, ec2.InstanceSize.SMALL),
      machineImage: ec2.MachineImage.latestAmazonLinux2023({ cpuType: ec2.AmazonLinuxCpuType.ARM_64 }),
      securityGroup: tunnelGroup,
      keyPair: ec2.KeyPair.fromKeyPairName(this, "TunnelKey", sshKeyName),
      associatePublicIpAddress: true,
      requireImdsv2: true,
    });
    tunnel.userData.addCommands(
      "dnf install -y socat",
      "cat > /etc/systemd/system/invaria-model-proxy.service <<'EOF'",
      "[Unit]",
      "Description=Forward private model traffic to laptop SSH tunnel",
      "After=network-online.target",
      "[Service]",
      "ExecStart=/usr/bin/socat TCP-LISTEN:11434,bind=0.0.0.0,reuseaddr,fork TCP:127.0.0.1:11435",
      "Restart=always",
      "[Install]",
      "WantedBy=multi-user.target",
      "EOF",
      "systemctl daemon-reload",
      "systemctl enable --now invaria-model-proxy.service",
    );

    new CfnOutput(this, "TunnelPublicIp", { value: tunnel.instancePublicIp });
    new CfnOutput(this, "ApiRepositoryUri", { value: apiRepository.repositoryUri });
    new CfnOutput(this, "WebRepositoryUri", { value: webRepository.repositoryUri });
    const oidc = new iam.OpenIdConnectProvider(this, "GithubOidc", {
      url: "https://token.actions.githubusercontent.com",
      clientIds: ["sts.amazonaws.com"],
    });
    const deployRole = new iam.Role(this, "GithubDeployRole", {
      assumedBy: new iam.FederatedPrincipal(oidc.openIdConnectProviderArn, {
        StringEquals: {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
          "token.actions.githubusercontent.com:sub": "repo:shashankk-42@112227783/invaria@1365311002:environment:invaria-pilot",
        },
      }, "sts:AssumeRoleWithWebIdentity"),
    });
    deployRole.addToPolicy(new iam.PolicyStatement({ actions: ["sts:AssumeRole"], resources: [`arn:aws:iam::${this.account}:role/cdk-*`] }));
    deployRole.addToPolicy(new iam.PolicyStatement({ actions: ["ecr:GetAuthorizationToken", "cloudformation:DescribeStacks", "ssm:GetParameter"], resources: ["*"] }));
    deployRole.addToPolicy(new iam.PolicyStatement({
      actions: ["ecs:ListClusters", "ecs:ListServices", "ecs:DescribeServices"],
      resources: ["*"],
    }));
    deployRole.addToPolicy(new iam.PolicyStatement({ actions: ["ecr:*"], resources: [apiRepository.repositoryArn, webRepository.repositoryArn] }));
    new CfnOutput(this, "GithubDeployRoleArn", { value: deployRole.roleArn });
    if (imageTag === "bootstrap") return;

    const cluster = new ecs.Cluster(this, "Cluster", { vpc });
    const apiTask = new ecs.FargateTaskDefinition(this, "ApiTask", {
      cpu: 2048,
      memoryLimitMiB: 4096,
      ephemeralStorageGiB: 21,
    });
    apiTask.addContainer("Api", {
      image: ecs.ContainerImage.fromEcrRepository(apiRepository, imageTag),
      command: ["python", "-m", "invaria.aws_entrypoint"],
      logging: ecs.LogDrivers.awsLogs({ streamPrefix: "api", logGroup: new logs.LogGroup(this, "ApiLogs", { retention: logs.RetentionDays.ONE_WEEK, removalPolicy: RemovalPolicy.DESTROY }) }),
      environment: {
        INVARIA_DEPLOYMENT: "production",
        INVARIA_SEMGREP_ENABLED: "false",
        INVARIA_ALLOWED_HOSTS: '["api.invaria.local","127.0.0.1"]',
        INVARIA_CORS_ORIGINS: "[]",
        INVARIA_DB_HOST: database.dbInstanceEndpointAddress,
        INVARIA_OLLAMA_URL: `http://${tunnel.instancePrivateIp}:11434`,
      },
      secrets: {
        INVARIA_DB_USER: ecs.Secret.fromSecretsManager(database.secret, "username"),
        INVARIA_DB_PASSWORD: ecs.Secret.fromSecretsManager(database.secret, "password"),
        INVARIA_API_TOKEN: ecs.Secret.fromSecretsManager(apiToken),
      },
      portMappings: [{ containerPort: 8000 }],
    });
    const api = new ecs.FargateService(this, "ApiService", {
      cluster, taskDefinition: apiTask, desiredCount: 1,
      securityGroups: [apiGroup],
      vpcSubnets: { subnetType: ec2.SubnetType.PRIVATE_WITH_EGRESS },
      cloudMapOptions: { name: "api", cloudMapNamespace: cluster.addDefaultCloudMapNamespace({ name: "invaria.local" }) },
      // The API holds an exclusive database runner lock, so replacements must
      // stop the old task before starting the new one.
      minHealthyPercent: 0,
      maxHealthyPercent: 100,
      circuitBreaker: { rollback: true },
    });
    api.node.addDependency(database);
    const webTask = new ecs.FargateTaskDefinition(this, "WebTask", { cpu: 512, memoryLimitMiB: 1024 });
    webTask.addContainer("Web", {
      image: ecs.ContainerImage.fromEcrRepository(webRepository, imageTag),
      environment: { INVARIA_API_URL: "http://api.invaria.local:8000" },
      secrets: { INVARIA_API_TOKEN: ecs.Secret.fromSecretsManager(apiToken) },
      logging: ecs.LogDrivers.awsLogs({ streamPrefix: "web", logGroup: new logs.LogGroup(this, "WebLogs", { retention: logs.RetentionDays.ONE_WEEK, removalPolicy: RemovalPolicy.DESTROY }) }),
      portMappings: [{ containerPort: 3000 }],
    });
    const web = new ecsPatterns.ApplicationLoadBalancedFargateService(this, "WebService", {
      cluster, taskDefinition: webTask, desiredCount: 1,
      publicLoadBalancer: true,
      openListener: false,
      listenerPort: 80,
      securityGroups: [webGroup],
      taskSubnets: { subnetType: ec2.SubnetType.PRIVATE_WITH_EGRESS },
      minHealthyPercent: 100,
      maxHealthyPercent: 200,
      circuitBreaker: { rollback: true },
    });
    web.loadBalancer.addSecurityGroup(loadBalancerGroup);
    web.targetGroup.configureHealthCheck({ path: "/health" });
    web.node.addDependency(api);

    const acl = new wafv2.CfnWebACL(this, "OperatorAcl", {
      scope: "REGIONAL",
      defaultAction: { block: {} },
      visibilityConfig: { cloudWatchMetricsEnabled: true, metricName: "invaria-operator", sampledRequestsEnabled: false },
      rules: [{
        name: "OperatorIp", priority: 0, action: { allow: {} },
        visibilityConfig: { cloudWatchMetricsEnabled: true, metricName: "operator-ip", sampledRequestsEnabled: false },
        statement: { ipSetReferenceStatement: {
          arn: new wafv2.CfnIPSet(this, "OperatorIpSet", { scope: "REGIONAL", ipAddressVersion: "IPV4", addresses: [operatorIp] }).attrArn,
          ipSetForwardedIpConfig: { headerName: "X-Forwarded-For", fallbackBehavior: "NO_MATCH", position: "LAST" },
        } },
      }],
    });
    new wafv2.CfnWebACLAssociation(this, "AclAssociation", { resourceArn: web.loadBalancer.loadBalancerArn, webAclArn: acl.attrArn });
    const distribution = new cloudfront.Distribution(this, "Distribution", {
      defaultBehavior: {
        origin: new origins.HttpOrigin(web.loadBalancer.loadBalancerDnsName, { protocolPolicy: cloudfront.OriginProtocolPolicy.HTTP_ONLY }),
        viewerProtocolPolicy: cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
        allowedMethods: cloudfront.AllowedMethods.ALLOW_ALL,
        cachePolicy: cloudfront.CachePolicy.CACHING_DISABLED,
        originRequestPolicy: cloudfront.OriginRequestPolicy.ALL_VIEWER,
      },
      defaultRootObject: "",
    });

    new CfnOutput(this, "Url", { value: `https://${distribution.domainName}` });
  }
}
