// Copyright (c) 2026 The MAZA post-quantum fork contributors
// Distributed under the MIT software license, see COPYING.
#ifndef MAZA_CRYPTO_PQREGTEST_H
#define MAZA_CRYPTO_PQREGTEST_H

#define MAZA_PQ_WITNESS_VERSION 2
#define MAZA_PQ_KEY_BYTES 1952
#define MAZA_PQ_SIG_BYTES 3309
#define MAZA_PQ_SIGOP_COST 64

#ifdef __cplusplus
extern "C" {
#endif
/* Fixed-size inputs; callers validate wire lengths before accessing them. */
int maza_pqregtest_verify(const unsigned char *key, const unsigned char *signature,
                          const unsigned char *digest);
#ifdef __cplusplus
}
#endif
#endif
