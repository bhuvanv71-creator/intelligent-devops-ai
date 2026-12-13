Intelligent DevOps AI



An AI-assisted DevOps automation platform for incident detection, analysis, recovery recommendations, and human-approved Docker recovery.



Overview



This project demonstrates how monitoring tools, workflow automation, local AI inference, and controlled recovery can work together to reduce manual DevOps incident-response effort.



It supports application health monitoring through Prometheus metrics and external HTTP availability checks using Blackbox Exporter. Alerts are routed through Alertmanager and n8n to a FastAPI recovery API, where incident evidence is evaluated and recovery requires explicit human approval.



Architecture



&#x20;                Application

&#x20;                     |

&#x20;             +-------+-------+

&#x20;             |               |

&#x20;             v               v

&#x20;          FastAPI         Nginx Demo

&#x20;             |               |

&#x20;             v               v

&#x20;        Prometheus <--- Blackbox Exporter

&#x20;             |

&#x20;             v

&#x20;        Alertmanager

&#x20;             |

&#x20;             v

&#x20;            n8n

&#x20;             |

&#x20;             v

&#x20;      FastAPI Recovery API

&#x20;             |

&#x20;             v

&#x20;     AI-assisted Analysis

&#x20;             |

&#x20;             v

&#x20;     Recovery Recommendation

&#x20;             |

&#x20;             v

&#x20;       Human Approval

&#x20;             |

&#x20;             v

&#x20;     Docker Container Restart

&#x20;             |

&#x20;             v

&#x20;     HTTP Health Verification

&#x20;             |

&#x20;             v

&#x20;     Prometheus Alert Resolution



Technology Stack



\* Python

\* FastAPI

\* Docker and Docker Compose

\* Prometheus

\* Blackbox Exporter

\* Alertmanager

\* n8n

\* Ollama

\* Git and GitHub



Features



\* Application failure simulation

\* FastAPI health metrics

\* Prometheus metrics collection

\* Blackbox HTTP availability monitoring

\* Alertmanager webhook integration

\* n8n production webhook workflow

\* Local AI-assisted incident analysis

\* Evidence-based recovery recommendations

\* Firing and resolved alert handling

\* Human approval and rejection endpoints

\* Allowlisted Docker container restart

\* Container status verification

\* Post-recovery HTTP verification

\* Recovery request history



Recovery Workflow



1\. An application failure occurs or is simulated.

2\. Prometheus detects an unhealthy application metric or a failed Blackbox HTTP probe.

3\. Alertmanager sends the alert to the n8n production webhook.

4\. n8n forwards incident information and alert status to FastAPI.

5\. FastAPI evaluates the incident evidence and alert state.

6\. A recovery recommendation is generated.

7\. If recovery is recommended, a pending approval request is created.

8\. A human approves or rejects the proposed action.

9\. On approval, FastAPI restarts the configured Docker container.

10\. Container status and HTTP availability are verified.

11\. Prometheus detects that the HTTP probe has recovered and the alert becomes inactive.



Resolved alerts and unrecognized incidents do not trigger recovery recommendations.



Demonstrated End-to-End Test



A real application outage and human-approved recovery were successfully demonstrated using the Nginx demo container.



Outage detection



\* Nginx demo container was intentionally stopped.

\* Blackbox Exporter detected HTTP failure (probe\_success = 0).

\* Prometheus generated the DemoApplicationUnavailable critical alert.

\* Alertmanager forwarded the alert through n8n to FastAPI.

\* FastAPI created a pending human-approval request.



Recovery



\* The recovery request was manually approved.

\* FastAPI restarted the configured ai-recovery-demo container.

\* Docker confirmed that the container was running.

\* The application returned HTTP 200.

\* Blackbox Exporter reported probe\_success = 1.

\* Prometheus reported both alert rules as healthy and inactive.



Verified results



Check	Result

Outage detection	Successful

Recovery recommendation	Successful

Human approval	Successful

Docker restart	Successful

Container status	Running

HTTP response	200 OK

Blackbox probe	1 (success)

Prometheus alert state	Inactive



Installation



Prerequisites



\* Python 3.12+

\* Docker Desktop or Docker Engine

\* Ollama

\* Git

\* Prometheus, Alertmanager, Blackbox Exporter and n8n configured for the project



Clone the repository



git clone https://github.com/bhuvanv71-creator/intelligent-devops-ai.git

cd intelligent-devops-ai



Start FastAPI



python -m uvicorn app:app --host 0.0.0.0 --port 8000 --reload



API documentation: http://localhost:8000/docs



Install the required Python dependencies before starting the application. Complete dependency and service setup instructions will be added as the project is prepared for fresh installations.



Security



\* Recovery actions require human approval.

\* Recovery is restricted to configured actions and containers.

\* AI recommendations are not executed as arbitrary shell commands.

\* Never commit API keys, passwords, private keys, or environment secrets.

\* Production deployment requires authentication, authorization, audit logging, and additional security controls.



Current Limitations



\* This is a local development prototype, not a production-ready multi-tenant platform.

\* Recovery currently targets a configured Docker container.

\* Authentication and role-based access control are not yet implemented.

\* Incident history and approval records are not yet backed by a production-grade persistent database.

\* Production deployment requires additional security, reliability, and scalability work.



Roadmap



\* Incident monitoring dashboard

\* Persistent incident and approval history

\* Authentication and role-based access control

\* Audit logging

\* Multi-customer configuration

\* Automated integration testing

\* Improved container health and recovery policies

\* Production deployment and packaging



Project Status



Working local prototype with demonstrated Blackbox HTTP monitoring, n8n webhook integration, and human-approved Docker recovery.



Author



Bhovan Verma



GitHub: https://github.com/bhuvanv71-creator

