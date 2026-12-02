#pragma once
#include <string>

#include <glad/glad.h>

// GLSL version used by every shader in the GUI.
//
// NanoVG's GL3 backend hardcodes "#version 150 core", and the plugin's own
// shaders were written against "#version 330 core". Neither compiles on
// drivers that stop at OpenGL 3.1 / GLSL 1.40 -- notably the Raspberry Pi's
// V3D, which reports "GLSL 1.50 is not supported. Supported versions are:
// 1.10, 1.20, 1.30, 1.40, 1.00 ES, and 3.00 ES". AETHER_GL31 drops the
// plugin's shaders to GLSL 1.40, which that driver accepts; NanoVG's own
// shaders are dealt with in cmake/TargetNanoVG.cmake. Nothing here needs
// more than 1.40: these shaders use in/out, plain uniforms and no textures.
#ifdef AETHER_GL31
#	define AETHER_GLSL_HEADER "#version 140\n"
#else
#	define AETHER_GLSL_HEADER "#version 330 core\n"
#endif

// Vertex attribute locations, bound by name at link time instead of with
// layout(location = ...), which needs GLSL 3.30.
#define AETHER_ATTRIB_POS 0
#define AETHER_ATTRIB_UV  1

class Shader {
public:
	Shader() = default;
	Shader(Shader&& other) noexcept;
	Shader(const char* vert, const char* frag);

	~Shader();

	Shader& operator=(Shader&& other) noexcept;
	Shader& operator=(const Shader& other) = delete;

	operator bool() const;

	void set_float(const std::string& name, float val);
	void set_vec_float(const std::string& name, float v0, float v1);
	void set_int(const std::string& name, int val);
	void set_texture(const std::string& name, GLenum tex);

	void use();
	void draw();
private:
	static GLuint compile_shaders(const char* vert, const char* frag);

	GLuint vao_id = 0, uv_id = 0, vb_id = 0;
	GLuint program = 0;
};
