package external_dns.policy.manifests

import rego.v1

test_refuse_noop if {
	"ExternalDNS requires an ownership registry" in deny with input as fixture("noop")
}

test_accept_txt_ownership if {
	result := deny with input as fixture("txt")
	not "ExternalDNS requires an ownership registry" in result
}

fixture(registry) := {
	"kind": "HelmRelease",
	"metadata": {"name": "external-dns"},
	"spec": {"values": {"registry": registry}},
}
