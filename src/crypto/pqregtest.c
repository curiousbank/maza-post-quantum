// Copyright (c) 2026 The MAZA post-quantum fork contributors
// Distributed under the MIT software license, see COPYING.
#include "pqregtest.h"

/* Portable, verification-only FIPS 204 implementation. No RNG or private key. */
#define MLD_CONFIG_PARAMETER_SET 65
#define MLD_CONFIG_NO_KEYPAIR_API
#define MLD_CONFIG_NO_SIGN_API
#define MLD_CONFIG_NO_RANDOMIZED_API
#include "vendor/mldsa-native/mldsa/mldsa_native.c"
#include "vendor/mldsa-native/mldsa/mldsa_native.h"

#if MAZA_PQ_KEY_BYTES != MLDSA65_PUBLICKEYBYTES || MAZA_PQ_SIG_BYTES != MLDSA65_BYTES
#error Unexpected ML-DSA-65 encoding
#endif

int maza_pqregtest_verify(const unsigned char *key, const unsigned char *signature,
                          const unsigned char *digest)
{
    static const unsigned char context[] =
        "MAZA/pqregtest/v1/6e5c0cd5e370314129f612184fb999b4a2a41e3e6f1c5e5aa3b9a404570cb099";
    return PQCP_MLDSA_NATIVE_MLDSA65_verify(signature, digest, 32, context, sizeof(context) - 1, key);
}
