from kuberai.dashboard.service import widget_id_for_category


def test_widget_id_slugifies_category():
    assert widget_id_for_category("Cloud Hosting") == "category-spend:cloud-hosting"


def test_widget_id_collapses_punctuation_and_repeated_separators():
    assert widget_id_for_category("AWS / EC2 -- Prod!!") == "category-spend:aws-ec2-prod"


def test_widget_id_is_stable_for_same_category_different_case():
    assert widget_id_for_category("SaaS Tools") == widget_id_for_category("saas tools")
