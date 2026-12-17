// Declarative Jenkins pipeline for the IP Geolocation and Network Mapper.
// Triggered by a GitHub push webhook (with SCM polling as a fallback for
// lab networks where GitHub cannot reach Jenkins). Runs lint + unit tests,
// publishes the JUnit report, and posts the result to Webex Teams.
//
// Jenkins setup (one time):
//   1. Install the Git, GitHub and JUnit plugins.
//   2. Add two "Secret text" credentials: webex-token and webex-room-id.
//   3. New Item > Pipeline > "Pipeline script from SCM" > this repo, branch */main.
//   4. In GitHub: Settings > Webhooks > http://<jenkins-host>:8080/github-webhook/

pipeline {
    agent any

    triggers {
        githubPush()
        pollSCM('H/5 * * * *')
    }

    environment {
        WEBEX_TOKEN   = credentials('webex-token')
        WEBEX_ROOM_ID = credentials('webex-room-id')
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Set up Python') {
            steps {
                sh '''
                    python3 -m venv venv
                    . venv/bin/activate
                    pip install --quiet --upgrade pip
                    pip install --quiet -r requirements-dev.txt
                '''
            }
        }

        stage('Lint') {
            steps {
                sh '. venv/bin/activate && flake8'
            }
        }

        stage('Unit Tests') {
            steps {
                sh '''
                    . venv/bin/activate
                    mkdir -p test-results
                    python -m pytest --junitxml=test-results/junit.xml
                '''
            }
            post {
                always {
                    junit 'test-results/junit.xml'
                }
            }
        }
    }

    post {
        success {
            sh '''
                . venv/bin/activate
                python - <<'EOF'
import os
from ipmapper.webex import send_message
send_message(
    "**Build SUCCESS** :white_check_mark: cicd-deployment-tracker "
    f"#{os.environ['BUILD_NUMBER']} on {os.environ.get('GIT_BRANCH', 'main')}\\n"
    f"All unit tests passed. {os.environ['BUILD_URL']}"
)
EOF
            '''
        }
        failure {
            sh '''
                curl -s -X POST https://webexapis.com/v1/messages \
                  -H "Authorization: Bearer $WEBEX_TOKEN" \
                  -H "Content-Type: application/json" \
                  -d "{\\"roomId\\": \\"$WEBEX_ROOM_ID\\", \\"markdown\\": \\"**Build FAILED** :x: cicd-deployment-tracker #$BUILD_NUMBER. Check $BUILD_URL\\"}"
            '''
        }
    }
}
