# Gancho del final de FUN_088ef0d8: el juego iba a hacer `jr t9` (BeatMatcher::SetTrack) con
# a0 = song+0x19c y a1 = pista inicial. Llamamos a song_init_c(a0, a1), que puede sustituir la
# partitura y devuelve la pista inicial; luego seguimos a t9 con a1 = esa pista.
	.set noreorder
	.text
	.global hk_song_init
	.ent hk_song_init
hk_song_init:
	addiu $sp, $sp, -16
	sw    $ra, 0($sp)
	sw    $a0, 4($sp)
	sw    $t9, 8($sp)
	jal   song_init_c
	nop
	move  $a1, $v0
	lw    $ra, 0($sp)
	lw    $a0, 4($sp)
	lw    $t9, 8($sp)
	jr    $t9
	addiu $sp, $sp, 16
	.end hk_song_init

# Entrada del gancho de validación. Los dos datos de delante son la puerta para rbmulti: sigue el `jal` que
# ponemos en 0x08a2e7c4 hasta aquí, comprueba la marca "RBCA" y llama a api_refresh(carpeta).
	.align 3
	.word 0x41434252
	.word api_refresh
	.global hk_verify_entry
hk_verify_entry:
	j     hk_verify
	nop
