"""
Router: POST /api/iac/generate
Member 1 — Feature A, Step A7
Generates Terraform + Dockerfile from a chosen stack name.
"""
from fastapi import APIRouter
from pydantic import BaseModel
from services.iac_generator import generate_terraform, generate_dockerfile

router = APIRouter()


class IaCRequest(BaseModel):
    stack_name: str        # e.g. "fargate-rag"
    region: str = "us-east-1"
    instance_type: str = "t3.medium"


class IaCResponse(BaseModel):
    terraform_hcl: str
    dockerfile: str


@router.post("/iac/generate", response_model=IaCResponse)
def generate_iac(req: IaCRequest):
    """
    Learning checkpoint A7:
    Jinja2 renders Terraform + Dockerfile templates from the chosen stack.
    """
    return IaCResponse(
        terraform_hcl=generate_terraform(req.stack_name, req.region, req.instance_type),
        dockerfile=generate_dockerfile(req.stack_name),
    )
