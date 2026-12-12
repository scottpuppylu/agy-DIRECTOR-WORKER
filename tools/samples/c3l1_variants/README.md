Fake variant folders for test_ki_251_variant_block_rules (5.0.0 C3L1, KI-251): `rules_purpose_check.py check
--tools-dir tools/samples/c3l1_variants/tools` reads adapters/*/VARIANT.json here (the tools folder itself does not
need to exist). good: one module that passes. bad: modules with every kind of problem (a stopped negative, a failing
probe, a module that cannot be loaded), a missing module and a path
outside the repo. notlist: block_rule_modules that is not a list. junk: a VARIANT.json that is not JSON. old.bak-1: a
reinstall backup, skipped. plain: no block_rule_modules, not listed. Test data only, never installed.
