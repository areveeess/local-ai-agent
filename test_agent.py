from agent import fingerprints

def test_same_arguments_with_different_order():
    assert fingerprints("get_wiki_page",{"title": "x", "focus": "y"}) == fingerprints("get_wiki_page",{"focus": "y", "title": "x"})
    
def test_different_name_with_same_arguments():    
    assert fingerprints("get_wiki_page",{"title": "x", "focus": "y"}) != fingerprints("search_wiki",{"focus": "y", "title": "x"})

def test_same_name_with_different_arguments():    
    assert fingerprints("get_wiki_page",{"title": "x", "focus": "y"}) != fingerprints("get_wiki_page",{"title": "y", "focus": "x"})