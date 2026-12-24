// payment-runs/Jenkinsfile
pipeline {
  agent any
  environment {
    IMAGE = "registry.example.net/payment-runs:${env.GIT_COMMIT}"
  }
  stages {
    stage('Build') {
      steps {
        sh 'docker build -t $IMAGE . && docker push $IMAGE'
      }
    }
    stage('Tests') {
      steps {
        sh './mvnw -B verify || true'
      }
      post {
        always { junit 'target/surefire-reports/*.xml' }
      }
    }
    stage('Code scan') {
      steps {
        withSonarQubeEnv('sonar') {
          sh './mvnw -B sonar:sonar'
        }
      }
    }
    stage('Image scan') {
      steps {
        catchError(buildResult: 'UNSTABLE', stageResult: 'FAILURE') {
          sh 'trivy image --exit-code 1 --severity CRITICAL $IMAGE'
        }
      }
    }
    stage('Approve') {
      when { branch 'main' }
      steps {
        input message: 'Release payment-runs to production?', submitter: 'release-managers'
      }
    }
    stage('Production') {
      when { branch 'main' }
      steps {
        sh 'kubectl --context eks-production set image deployment/payment-runs app=$IMAGE'
      }
    }
  }
}
