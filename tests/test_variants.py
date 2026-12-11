"""An Exercise's Variants: the sets of values it plays with, one per Attempt,
filled into its {{placeholders}} (see docs/adr/0003)."""
from game.models import DocLink, Exercise

VARIANTS = [
    {"name": "web", "image": "nginx:1.25", "replicas": 3},
    {"name": "shop", "image": "nginx:1.27", "replicas": 4},
]


def deployment_exercise(**overrides):
    fields = dict(
        id="cka-02-deploy-t1",
        prompt="Create a Deployment named `{{name}}` running `{{image}}` with {{replicas}} replicas.",
        hints=["kubectl create deployment {{name}} --image={{image}} --replicas={{replicas}} -n game-lab"],
        setup=["kubectl delete deployment {{name}} -n game-lab --ignore-not-found"],
        cleanup=["kubectl delete deployment {{name}} -n game-lab --ignore-not-found"],
        checks=[
            {"type": "replica_count", "kind": "deployment", "name": "{{name}}", "namespace": "game-lab",
             "expected": "{{replicas}}"},
            {"type": "container_image", "kind": "deployment", "name": "{{name}}", "namespace": "game-lab",
             "expected": "{{image}}"},
        ],
        exam_tip="kubectl rollout status deployment/{{name}} watches it roll out.",
        docs=[DocLink(url="https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#creating-a-deployment")],
        variants=VARIANTS,
    )
    fields.update(overrides)
    return Exercise(**fields)


def test_the_first_variant_fills_every_placeholder():
    exercise = deployment_exercise().for_variant(0)

    assert exercise.prompt == "Create a Deployment named `web` running `nginx:1.25` with 3 replicas."
    assert exercise.hints == ["kubectl create deployment web --image=nginx:1.25 --replicas=3 -n game-lab"]
    assert exercise.setup == ["kubectl delete deployment web -n game-lab --ignore-not-found"]
    assert exercise.cleanup == ["kubectl delete deployment web -n game-lab --ignore-not-found"]
    assert exercise.checks[1]["name"] == "web"
    assert exercise.checks[1]["expected"] == "nginx:1.25"
    assert exercise.exam_tip == "kubectl rollout status deployment/web watches it roll out."


def test_another_variant_fills_in_its_own_values():
    exercise = deployment_exercise().for_variant(1)

    assert exercise.prompt == "Create a Deployment named `shop` running `nginx:1.27` with 4 replicas."
    assert exercise.cleanup == ["kubectl delete deployment shop -n game-lab --ignore-not-found"]


def test_a_value_that_is_a_whole_field_keeps_its_type():
    # replica_count compares numbers, so "{{replicas}}" must become 3, not "3"
    assert deployment_exercise().for_variant(0).checks[0]["expected"] == 3


def test_variant_numbers_wrap_round():
    assert deployment_exercise().for_variant(2).prompt == deployment_exercise().for_variant(0).prompt


def test_rendering_leaves_the_exercise_itself_unchanged():
    exercise = deployment_exercise()

    exercise.for_variant(1)

    assert exercise.checks[0]["name"] == "{{name}}"
    assert exercise.prompt.startswith("Create a Deployment named `{{name}}`")


def test_an_exercise_without_variants_is_the_same_whatever_the_variant():
    exercise = deployment_exercise(prompt="Create a Deployment named `web`.", variants=[])

    assert exercise.for_variant(3).prompt == "Create a Deployment named `web`."


def test_other_braces_are_left_alone():
    # jsonpath and kubectl's go-templates use braces too
    exercise = deployment_exercise(
        hints=["kubectl get deploy {{name}} -o jsonpath='{.spec.replicas}'",
               "kubectl get deploy -o go-template='{{.metadata.name}}'"],
    )

    assert exercise.for_variant(0).hints == [
        "kubectl get deploy web -o jsonpath='{.spec.replicas}'",
        "kubectl get deploy -o go-template='{{.metadata.name}}'",
    ]


def test_placeholders_lists_every_name_the_exercise_uses():
    assert deployment_exercise().placeholders() == {"name", "image", "replicas"}
