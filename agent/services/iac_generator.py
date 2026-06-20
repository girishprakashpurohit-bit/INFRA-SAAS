"""
Service: IaC Generator — Terraform HCL + Dockerfile via Jinja2
Member 1 — Feature A, Step A7
Learning: Jinja2 templating, Terraform basics, Docker basics
"""
from jinja2 import Environment, FileSystemLoader
from pathlib import Path

TEMPLATE_DIR = Path(__file__).parent.parent / "templates"


def generate_terraform(stack_name: str, region: str, instance_type: str) -> str:
    env = Environment(loader=FileSystemLoader(str(TEMPLATE_DIR / "terraform")))
    try:
        tmpl = env.get_template(f"{stack_name}.tf.j2")
        return tmpl.render(region=region, instance_type=instance_type)
    except Exception:
        # Fallback: generic template
        tmpl = env.get_template("generic.tf.j2")
        return tmpl.render(region=region, instance_type=instance_type, stack_name=stack_name)


def generate_dockerfile(stack_name: str) -> str:
    env = Environment(loader=FileSystemLoader(str(TEMPLATE_DIR / "docker")))
    try:
        tmpl = env.get_template(f"{stack_name}.dockerfile.j2")
        return tmpl.render()
    except Exception:
        tmpl = env.get_template("generic.dockerfile.j2")
        return tmpl.render(stack_name=stack_name)
