"""Four synthetic Jenkinsfiles. `expect` lists the manual and security ids a reviewer would flag by hand."""

SAMPLES = {
    "java-service": {"title": "Java service: build, parallel checks, approval, prod deploy", "expect": ["SEC-NO-SCAN"], "text": """pipeline {
  agent { label 'linux-build' }
  environment {
    REGISTRY = 'registry.example.internal'
    DEPLOY_TOKEN = credentials('deploy-token')
  }
  options { timeout(time: 40, unit: 'MINUTES') }
  parameters { string(name: 'IMAGE_TAG', defaultValue: 'dev') }
  stages {
    stage('Build') {
      steps {
        sh 'mvn -B -DskipTests package'
        archiveArtifacts artifacts: 'target/*.jar'
      }
    }
    stage('Checks') {
      parallel {
        stage('Unit tests') {
          steps {
            retry(2) {
              sh 'mvn -B test'
            }
            junit 'target/surefire-reports/*.xml'
          }
        }
        stage('Lint') {
          steps {
            sh 'mvn -B checkstyle:check'
          }
        }
      }
    }
    stage('Image') {
      steps {
        withCredentials([usernamePassword(credentialsId: 'registry-login', usernameVariable: 'REG_USER', passwordVariable: 'REG_PASS')]) {
          sh 'docker login -u $REG_USER -p $REG_PASS $REGISTRY'
          sh "docker build -t $REGISTRY/orders:${BUILD_NUMBER} ."
          sh "docker push $REGISTRY/orders:${BUILD_NUMBER}"
        }
      }
    }
    stage('Deploy staging') {
      when { branch 'main' }
      steps {
        sh 'helm upgrade --install orders ./chart -n staging'
      }
    }
    stage('Deploy production') {
      input {
        message 'Release to production?'
        submitter 'release-managers'
      }
      steps {
        timeout(time: 15, unit: 'MINUTES') {
          sh 'helm upgrade --install orders ./chart -n prod'
        }
      }
    }
  }
  post {
    failure {
      slackSend channel: '#builds', message: 'orders pipeline failed'
    }
    always {
      sh 'docker logout $REGISTRY'
    }
  }
}
"""},
    "node-nightly": {"title": "Node app: nightly cron, branch rules, a scan already present", "expect": [], "text": """pipeline {
  agent { docker { image 'node:20.11-alpine' } }
  triggers { cron('H 2 * * 1-5') }
  stages {
    stage('Install') {
      steps {
        sh 'npm ci'
      }
    }
    stage('Test') {
      steps {
        sh 'npm test -- --ci'
        junit 'reports/junit.xml'
      }
    }
    stage('Security scan') {
      steps {
        sh 'npx semgrep --config auto src'
        sh 'npm audit --audit-level=high'
      }
    }
    stage('Publish') {
      when {
        branch 'release/*'
      }
      steps {
        sh 'npm publish --access restricted'
      }
    }
  }
}
"""},
    "legacy-shared-lib": {"title": "Legacy pipeline: shared library, downstream job, Groovy, risky shell", "expect": ["SHARED-LIB", "DOWNSTREAM-JOB", "GROOVY-SCRIPT", "PLUGIN-SONAR", "WHEN-EXPRESSION", "TOOL-INSTALL", "SEC-CURL-PIPE-SH", "SEC-HARDCODED-SECRET", "SEC-PROD-NO-APPROVAL"], "text": """@Library('acme-pipeline-utils') _
pipeline {
  agent any
  tools { maven 'M3' }
  environment {
    DB_PASSWORD = 'Sup3rS3cretValue'
  }
  stages {
    stage('Prepare') {
      steps {
        sh 'curl -fsSL https://get.example.org/install.sh | bash'
        script {
          def v = readMavenPom().getVersion()
          env.APP_VERSION = v
        }
      }
    }
    stage('Quality') {
      steps {
        withSonarQubeEnv('sonar-main') {
          sh 'mvn -B sonar:sonar'
        }
      }
    }
    stage('Release') {
      when {
        expression { return env.BRANCH_NAME == 'main' && params.RELEASE }
      }
      steps {
        build job: 'deploy-prod-pipeline', wait: true
        sh 'kubectl apply -f k8s/prod.yaml'
      }
    }
  }
}
"""},
    "python-lib": {"title": "Python library: small, clean, nothing to flag", "expect": [], "text": """pipeline {
  agent { docker { image 'python:3.11-slim' } }
  stages {
    stage('Test') {
      steps {
        sh 'pip install -e .[dev]'
        sh 'pytest -q'
        junit 'report.xml'
      }
    }
    stage('Dependency scan') {
      steps {
        sh 'pip-audit'
        sh 'trivy fs --exit-code 1 .'
      }
    }
  }
}
"""},
}
