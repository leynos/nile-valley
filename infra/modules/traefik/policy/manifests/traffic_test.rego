package traefik.policy.manifests

import rego.v1

test_blank_or_non_string_policy if {
	not nonblank_policy("  ")
	not nonblank_policy(false)
	not nonblank_policy(null)
	nonblank_policy("Local")
}
