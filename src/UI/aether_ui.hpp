#include <chrono>
#include <cstdint>
#include <filesystem>

// Pugl
#include <pugl/pugl.hpp>

// LV2
#include <lv2/ui/ui.h>
#include <lv2/urid/urid.h>
#include <lv2/atom/forge.h>

namespace Aether {

	/*
		Pulsar UI
		Handles all ui related activities
	*/
	class UI {
	public:
		static constexpr const char* URI = "http://github.com/Dougal-s/Aether#ui";

		struct CreateInfo {
			void* parent;
			std::filesystem::path bundle_path;
			LV2UI_Controller controller;
			LV2UI_Write_Function write_function;
		};

		/*
			Creates and destroys the plugin ui
		*/
		explicit UI(const CreateInfo& create_info, LV2_URID_Map* map);
		UI(const UI&) = delete;
		~UI();

		UI& operator=(const UI&) = delete;

		/*
			Processes events and renders a new frame
			returns 0 on success and 1 on failure
		*/
		int update_display() noexcept;

		/*
			returns the current window dimensions
		*/
		int width() const noexcept;
		int height() const noexcept;

		/*
			returns the handle to the native window
		*/
		pugl::NativeView widget() noexcept;

		/*
			callback to update ui whenever a parameter is modified by the host
		*/
		void port_event(
			uint32_t port_index,
			uint32_t buffer_size,
			uint32_t format,
			const void* buffer
		) noexcept;

	private:
		struct URIs {
			LV2_URID atom_eventTransfer;
			LV2_URID atom_Int;
			LV2_URID atom_Vector;
			// custom uris
			LV2_URID ui_open;
			LV2_URID ui_close;

			LV2_URID peak_data;
			LV2_URID sample_count;
			LV2_URID peaks;

			LV2_URID sample_data;
			LV2_URID rate;
			LV2_URID channel;
			LV2_URID l_samples;
			LV2_URID r_samples;
		};

		URIs uris;
		LV2_Atom_Forge atom_forge;

		LV2UI_Write_Function m_write_function;
		LV2UI_Controller m_controller;

		class View;
		View* m_view;

		/*
			The host calls update_display() at its own rate -- jalv uses 60 Hz
			-- and this window repaints in full each time, which is most of
			what the GUI costs on a Pi and more again over VNC, where every
			frame is re-encoded. Redraws are capped instead; AETHER_UI_FPS
			overrides the default, and 0 removes the cap.
		*/
		std::chrono::steady_clock::duration m_frame_interval;
		std::chrono::steady_clock::time_point m_last_draw;

		static std::chrono::steady_clock::duration frame_interval_from_env() noexcept;

		/*
			Opening size as a fraction of the design size (1230x700). Both the
			GL fill and the VNC encoding behind it scale with the pixel count,
			so three quarters costs a little over half as much to draw. The
			layout is proportional, so this shrinks the panel rather than
			cropping it. AETHER_UI_SCALE overrides.
		*/
		static double window_scale_from_env() noexcept;

		View* create_view(const CreateInfo& createInfo);

		/*
			map uris to use for plugin <-> UI communication
		*/
		void map_uris(LV2_URID_Map* map) noexcept;
	};
}
