"""The views feed Power BI. If they are wrong, every chart is wrong."""
VIEWS = {"vw_complaints": "fact_complaint", "vw_date": "dim_date", "vw_company": "dim_company",
         "vw_product": "dim_product", "vw_issue": "dim_issue", "vw_state": "dim_state",
         "vw_response": "dim_response"}


def test_views_have_as_many_rows_as_their_tables(fetch):
    for view, table in VIEWS.items():
        assert fetch(f"SELECT COUNT(*) FROM {view}") == fetch(f"SELECT COUNT(*) FROM {table}"), view


def test_view_totals_match_the_original_files(fetch, sample):
    from collections import Counter
    texts = Counter(r.text for r in sample)
    (late, money, copied, military, older, length), = fetch(
        "SELECT SUM(is_late), SUM(is_money_back), SUM(is_copied_text), SUM(military_group = 'Servicemember'), "
        "SUM(age_group = 'Older American'), SUM(text_length) FROM vw_complaints")
    assert late == sum(r.timely == "No" for r in sample)
    assert money == sum(r.response == "Closed with monetary relief" for r in sample)
    assert copied == sum(texts[r.text] > 1 for r in sample)
    assert military == sum("Servicemember" in r.tags for r in sample)
    assert older == sum("Older American" in r.tags for r in sample)
    assert length == sum(len(r.text) for r in sample)


def test_private_or_heavy_columns_are_not_in_the_report(fetch):
    columns = {c for (c,) in fetch("SELECT column_name FROM information_schema.columns "
                                   "WHERE table_schema = DATABASE() AND table_name LIKE 'vw\\_%'")}
    assert not columns & {"narrative", "zip_code", "text_hash"}
