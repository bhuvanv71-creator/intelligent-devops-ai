Intelligent DevOps AI



An AI-assisted DevOps automation platform for incident detection, analysis, recovery recommendations, and human-approved Docker recovery.



Overview



This project demonstrates how monitoring tools, workflow automation, local AI inference, and controlled recovery can work together to reduce manual DevOps incident-response effort.



Architecture



Application Failure

&#x20;      |

&#x20;      v

&#x20;   FastAPI

&#x20;      |

&#x20;      v

&#x20; Prometheus

&#x20;      |

&#x20;      v

&#x20;Alertmanager

&#x20;      |

&#x20;      v

&#x20;     n8n

&#x20;      |

&#x20;      v

FastAPI Recovery API

&#x20;      |

&#x20;      v

AI-assisted Recommendation

&#x20;      |

&#x20;      v

&#x20; Human Approval

&#x20;      |

&#x20;      v

Docker Container Restart

&#x20;      |

&#x20;      v

Application Verification



Technology Stack



\* Python

\* FastAPI

\* Docker and Docker Compose

\* Prometheus

\* Alertmanager

\* n8n

\* Ollama

\* Git and GitHub



Features



\* Application failure simulation

\* Prometheus metrics collection

\* Alertmanager webhook integration

\* n8n production workflow

\* Local AI-assisted incident analysis

\* Evidence-based recovery recommendations

\* Human approval and rejection endpoints

\* Allowlisted Docker container restart

\* Container status verification

\* Recovery request history



Recovery Workflow



1\. An application failure is simulated.

2\. Prometheus detects the unhealthy metric.

3\. Alertmanager sends the alert to n8n.

4\. n8n forwards incident information to FastAPI.

5\. FastAPI evaluates the incident evidence.

6\. A recovery recommendation is generated.

7\. A pending approval request is created.

8\. A human approves or rejects the action.

9\. On approval, FastAPI restarts the configured Docker container.

10\. Container status and application availability are verified.



Successful Test



\* Recovery status: recovered

\* Container: ai-recovery-demo

\* Container status: running

\* Application HTTP response: 200 OK



Installation



Prerequisites



\* Python 3.12+

\* Docker Desktop or Docker Engine

\* Ollama

\* Git



Clone the repository



git clone https://github.com/bhuvanv71-creator/intelligent-devops-ai.git

cd intelligent-devops-ai



Start FastAPI



python -m uvicorn app:app --host 0.0.0.0 --port 8000 --reload



API documentation: http://localhost:8000/docs



Install the required Python dependencies before starting the application. The complete dependency and service setup instructions will be added as the project is prepared for fresh installations.



Security



\* Recovery actions require human approval.

\* Recovery is restricted to configured actions and containers.

\* AI recommendations are not executed as arbitrary shell commands.

\* Never commit API keys, passwords, private keys, or environment secrets.

\* Production deployment requires authentication, authorization, audit logging, and additional security controls.



Current Limitations



\* Prometheus currently monitors a simulated FastAPI health metric rather than directly monitoring the Nginx container.

\* Recovery currently targets a configured Docker container.

\* This is a local development prototype, not a production-ready multi-tenant platform.

\* Authentication and role-based access control are not yet implemented.



Roadmap



\* Real Docker container health monitoring

\* Incident monitoring dashboard

\* Persistent incident and approval history

\* Authentication and role-based access control

\* Audit logging

\* Multi-customer configuration

\* Automated integration testing

\* Production deployment and packaging



Project Status



Working local prototype with a demonstrated production webhook flow and human-approved Docker recovery.



Author



Bhuvan Verma



GitHub: https://github.com/bhuvanv71-creator

