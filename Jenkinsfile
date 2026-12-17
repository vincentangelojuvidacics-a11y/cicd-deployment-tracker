// GitHub-Triggered CI/CD Deployment Tracker (Runtime Rebels, IT26210 DEVASC).
//
// A GitHub push webhook starts this pipeline (SCM polling is the fallback for
// lab networks that GitHub cannot reach). Jenkins lints and unit-tests the
// codebase and deploys commits on main. The Python tracker (tracker/) then
// records the build and posts the result to a Webex Teams space.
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
        pollSCM('* * * * *')
    }

    environment {
        WEBEX_TOKEN     = credentials('webex-token')
        WEBEX_ROOM_ID   = credentials('webex-room-id')
        // Outside the workspace so the history survives workspace clean-ups.
        TRACKER_HISTORY = "${JENKINS_HOME}/tracker/build-history.json"
        DEPLOY_DIR      = "${JENKINS_HOME}/deployments/ip-mapper"
    }

    stages {
        stage('Checkout') {
            steps {
                script {
                    env.CURRENT_STAGE = 'Checkout'
                    env.DEPLOYED = 'false'
                }
                checkout scm
            }
        }

        stage('Set up Python') {
            steps {
                script { env.CURRENT_STAGE = 'Set up Python' }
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
                script { env.CURRENT_STAGE = 'Lint' }
                sh '. venv/bin/activate && flake8'
            }
        }

        stage('Unit Tests') {
            steps {
                script { env.CURRENT_STAGE = 'Unit Tests' }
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

        stage('Deploy') {
            // Only commits on main are deployed; other branches stop after the tests.
            when { expression { env.GIT_BRANCH == 'origin/main' || env.GIT_BRANCH == 'main' } }
            steps {
                script { env.CURRENT_STAGE = 'Deploy' }
                sh '''
                    rm -rf "$DEPLOY_DIR"
                    mkdir -p "$DEPLOY_DIR"
                    cp -r ipmapper requirements.txt "$DEPLOY_DIR"/
                    git rev-parse HEAD > "$DEPLOY_DIR/DEPLOYED_COMMIT"
                    # Smoke test: the deployed copy must import cleanly.
                    cd "$DEPLOY_DIR"
                    "$WORKSPACE/venv/bin/python" -c "import ipmapper; print('Deployed', ipmapper.__version__)"
                '''
                archiveArtifacts artifacts: 'ipmapper/**, requirements.txt', fingerprint: true
                script { env.DEPLOYED = 'true' }
            }
        }
    }

    post {
        always {
            withEnv(["BUILD_STATUS=${currentBuild.currentResult}"]) {
                sh '''
                    FLAGS=""
                    if [ "$DEPLOYED" = "true" ]; then FLAGS="--deployed"; fi
                    if [ -x venv/bin/python ]; then PY=venv/bin/python; else PY=python3; fi
                    $PY -m tracker notify --status "$BUILD_STATUS" --stage "$CURRENT_STAGE" $FLAGS || true
                '''
            }
        }
    }
}
