import * as pulumi from "@pulumi/pulumi";
import * as cloudrunv2 from "@pulumi/gcp/cloudrunv2";
import * as container from "@pulumi/gcp/container";
import * as sql from "@pulumi/gcp/sql";
import * as storage from "@pulumi/gcp/storage";

const config = new pulumi.Config();
const region = config.get("region") ?? "europe-west1";
const image = config.require("image");
const network = config.require("network");
const maxInstances = config.getNumber("maxInstances") ?? 20;
const poolSize = config.getNumber("dbPoolSize") ?? 4;
const maxConnections = config.getNumber("dbMaxConnections") ?? 100;

if (maxInstances * poolSize > maxConnections - 10) {
    throw new Error(`${maxInstances} instances x pool ${poolSize} exceeds ${maxConnections - 10} database connections`);
}

const db = new sql.DatabaseInstance("lending-db", {
    region,
    databaseVersion: "POSTGRES_16",
    deletionProtection: true,
    settings: {
        tier: "db-custom-2-7680",
        availabilityType: "REGIONAL",
        backupConfiguration: { enabled: true, pointInTimeRecoveryEnabled: true },
        ipConfiguration: { ipv4Enabled: false, privateNetwork: network },
        databaseFlags: [{ name: "max_connections", value: String(maxConnections) }],
    },
});

const api = new cloudrunv2.Service("repayments-api", {
    location: region,
    ingress: "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER",
    template: {
        scaling: { minInstanceCount: 1, maxInstanceCount: maxInstances },
        vpcAccess: { networkInterfaces: [{ network }], egress: "PRIVATE_RANGES_ONLY" },
        containers: [{
            image,
            envs: [
                { name: "DB_HOST", value: db.privateIpAddress },
                { name: "DB_POOL_SIZE", value: String(poolSize) },
            ],
        }],
    },
});

const documents = new storage.Bucket("loan-documents", {
    location: region,
    uniformBucketLevelAccess: true,
    publicAccessPrevention: "enforced",
    versioning: { enabled: true },
});

const cluster = new container.Cluster("lending-jobs", {
    location: region,
    enableAutopilot: true,
    network,
    deletionProtection: true,
});

export const apiUri = api.uri;
export const bucket = documents.name;
export const clusterName = cluster.name;
