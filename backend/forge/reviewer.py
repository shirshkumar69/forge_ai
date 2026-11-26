"""Structural reviewer. Not a semantic/security proof."""
import ast
import hashlib
import re

def review(spec, tests, original, updated, patch):
    tree=ast.parse(tests); ast.parse(updated)
    functions=[n.name for n in tree.body if isinstance(n,ast.FunctionDef) and n.name.startswith('test_')]
    headers=re.findall(r'^(?:--- a/|\+\+\+ b/)(.*)$',patch,re.M)
    checks={'new_test_functions':len(functions)>=3,'single_allowed_source_path':headers==[spec['path'],spec['path']], 'patch_nonempty':original!=updated,'feature_identifier_in_tests':spec['identifier'] in tests,'feature_identifier_in_source':spec['identifier'] in updated,'no_solution_import_in_tests':not any(isinstance(n,(ast.Import,ast.ImportFrom)) and 'forge' in ast.unparse(n) for n in ast.walk(tree)),'no_skip_or_xfail_markers':not any(isinstance(n,ast.Attribute) and n.attr in ('skip','skipif','xfail') for n in ast.walk(tree))}
    return {'checks':checks,'structural_pass':all(checks.values()),'test_functions':functions,'tests_sha256':hashlib.sha256(tests.encode()).hexdigest(),'limitations':['Role separation is structural, not independent human or model review.','Semantic novelty and official validation remain pending.']}
