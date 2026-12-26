package external_dns.policy.plan

import rego.v1

test_refuse_noop if {
	"ExternalDNS requires an ownership registry" in deny with input as fixture("noop")
}

test_accept_txt_ownership if {
	result := deny with input as fixture("txt")
	not "ExternalDNS requires an ownership registry" in result
}

fixture(registry) := {
	"resource_changes": [
		{
			"type": "helm_release",
			"change": {"after": {"name": "external-dns", "values": [json.marshal({"registry": registry})]}},
		},
	],
}
