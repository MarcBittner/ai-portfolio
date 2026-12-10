"""Sample community issues (invented). The label is the profile and check a maintainer would pick."""

ISSUES = [
    {"id": "i1", "title": "Pod stuck Pending after scaling API to 2",
     "body": "Fresh install on our AKS cluster. First api pod is fine, the second one never starts. Events say something about a Multi-Attach error for the attachments volume.",
     "expect": ("aks", "storage")},
    {"id": "i2", "title": "Database crash loop on Raspberry Pi",
     "body": "Running k3s on a Pi 5. Everything pulls but the mssql pod restarts forever with exec format error.",
     "expect": ("k3s", "arch")},
    {"id": "i3", "title": "Deployment forbidden on OpenShift",
     "body": "helm install succeeds but no pods appear. oc get events shows unable to validate against any security context constraint, runAsUser: Invalid value: 1000.",
     "expect": ("openshift", "security")},
    {"id": "i4", "title": "Browser extension will not log in, certificate error",
     "body": "We are on EKS. The ingress comes up but the certificate is the controller's default one, so the extension and mobile app refuse to connect. Did the chart create a cert?",
     "expect": ("eks", "tls")},
    {"id": "i5", "title": "ImagePullBackOff in our offline environment",
     "body": "Our cluster has no internet access. All pods sit in ImagePullBackOff even though we copied the images to our internal registry.",
     "expect": ("airgap", "images")},
]

BY_ID = {i["id"]: i for i in ISSUES}
