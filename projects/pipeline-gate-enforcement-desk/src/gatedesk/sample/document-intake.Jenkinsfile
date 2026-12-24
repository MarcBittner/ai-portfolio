// document-intake/Jenkinsfile
pipeline {
  agent any
  environment {
    IMAGE = "registry.example.net/document-intake:${env.GIT_COMMIT}"
  }
  stages {
    stage('Build and test') {
      steps {
        sh './gradlew test'
        sh 'docker build -t $IMAGE . && docker push $IMAGE'
      }
    }
    stage('Scans') {
      when {
        not { branch 'hotfix/*' }
      }
      parallel {
        stage('Code scan') {
          steps { sh 'semgrep scan --config auto --error' }
        }
        stage('Image scan') {
          steps { sh 'trivy image --exit-code 1 --severity CRITICAL $IMAGE' }
        }
      }
    }
    stage('Production') {
      when {
        anyOf { branch 'main'; branch 'hotfix/*' }
      }
      input {
        message 'Release document-intake to production?'
        submitter 'release-managers'
      }
      steps {
        sh 'helm --kube-context eks-production upgrade --install document-intake ./chart --set image=$IMAGE'
      }
    }
  }
}
